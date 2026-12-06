#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""classify_yuragi_fine_llm.py — 3層分類の LLM 全件実読判定レーン
  --layer works | entities | allusion | topics
  台帳: work/yuragi/fine_llm/<layer>.jsonl（追記・再開対応）
  各ページ: 本文抜粋 + 候補 を提示、LLM が主語/テーマ/series/対象 を判定。
"""
import argparse, json, re, sys, time
from pathlib import Path
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_yuragi_l1_gen import call_llm, jl, l0_paths, unit_dirs

CONTENT = Path("C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
DATA = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi/fine_llm")
DATA.mkdir(exist_ok=True)
BATCH = 6
EXCERPT = 450

L2_VOCAB = ("人物設定,場所・地域設定,物品設定,技能・戦闘設定,種族設定,組織・勢力設定,"
            "世界観・概念設定,イベント・時間設定,言語・用語設定,地図・地誌設定,年代記・歴史設定,"
            "食文化設定,音楽設定,詩学設定,宗教・神格設定,魔法体系設定,技術・科学設定,"
            "政治・制度設定,心理・性格設定,TCG・ゲーム設定,系譜設定,姉妹系設定,設定質問,"
            "文献・記録設定,メタ設定,雑設定").split(",")

def fm_get(k, s):
    m = re.search(r'^%s: "?([^"\n]+)' % k, s, re.M)
    return m.group(1).strip() if m else ""

def norm(t):
    t = re.sub(r'[〔\[（(].*?[〕\]）)]', '', t)
    return re.sub(r'\s+', '', t).lower()

def load_entity_dict():
    ent = {}
    for f in (CONTENT / "entities").glob("*.md"):
        s = f.read_text(encoding="utf-8", errors="ignore")[:600]
        t = fm_get("title", s)
        if not t:
            continue
        ent[norm(t)] = t
        for a in re.split(r'[,、]', fm_get("aliases", s)):
            a = a.strip()
            if a and norm(a) not in ent:
                ent[norm(a)] = t
    return ent

def load_threads():
    thread_name = {}
    for f in (CONTENT / "works").glob("*.md"):
        s = f.read_text(encoding="utf-8", errors="ignore")
        for nm, tid in re.findall(r'^## (.+?)（YJ-T(\d+)）', s, re.M):
            thread_name.setdefault("YJ-T" + tid, Counter())[nm.strip()] += 1
    return {k: c.most_common(1)[0][0] for k, c in thread_name.items()}

def body_excerpt(s, n=EXCERPT):
    b = re.sub(r'^---.*?---', '', s, count=1, flags=re.S)
    b = re.sub(r'\s+', ' ', b.strip())
    return b[:n]

PROMPT_W = """あなたは『ゆらぎの神話』Wiki の編集者です。各ページの実体本文を読み、主語とテーマを判定してください。
主語(subject): ページ内容が主に説明している作中世界の固有名詞。候補に無ければ本文に現れる名称をそのまま（2〜20字）。「無」も可。
テーマ(l2): 次語彙から1つだけ: """ + "、".join(L2_VOCAB) + """
判定規則: 内容で判定する。形式（TCG 表・実況・一人語・ログ引用）は根拠にしない。表内の語でも内容が作中の地名・人物・神格なら内容側テーマ。
出力形式（各ページ1行・厳守・他出力不要）:
番号|主語|l2

"""

PROMPT_E = """あなたは『ゆらぎの神話』Wiki の編集者です。各実体（登場人物・物品・場所・種族等）について、その出自 series（原典となった実況スレッド名）を判定してください。
series 一覧から最も適合するものを選ぶ。候補提示があれば本文と照合して確認。判断不能は「不明」。
series 一覧:
{SERIES}
出力形式（各1行・厳守）:
番号|series名|不明

"""

PROMPT_A = """あなたは『ゆらぎの神話』Wiki の編集者です。各「実世界参照」ページについて、参照対象（作者・作品・地名・ブランド・人物・学術概念などの実世界対象）の名称を簡潔に判定してください。同一対象は表記を統一（例: 作品ならその作品名、作者なら作者名）。
出力形式（各1行・厳守）:
番号|対象名

"""

PROMPT_T = """あなたは『ゆらぎの神話』Wiki の編集者です。各概念・話題について、出自 series（原典スレッド名）を判定してください。series 一覧から選ぶ。複数 series 横断・一般概念は「横断」。
series 一覧:
{SERIES}
出力形式（各1行・厳守）:
番号|series名|横断

"""

def targets(layer):
    out = []
    if layer == "works":
        d = CONTENT / "works"
    elif layer == "entities":
        d = CONTENT / "entities"
    elif layer == "allusion":
        d = CONTENT / "allusion_entities"
    else:
        d = CONTENT / "topics"
    for f in sorted(d.glob("*.md")):
        if f.stem == "index":
            continue
        out.append(f)
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--layer", required=True, choices=["works", "entities", "allusion", "topics"])
    ap.add_argument("--max", type=int, default=100000)
    args = ap.parse_args()
    layer = args.layer

    ent = load_entity_dict()
    ent_keys = sorted(ent.keys(), key=len, reverse=True)
    threads = load_threads()
    series_names = sorted(set(threads.values()))

    ledger = DATA / (layer + ".jsonl")
    done = set()
    if ledger.is_file():
        for r in jl(ledger):
            done.add(r["slug"])
    print("resume: done", len(done), flush=True)

    files = [f for f in targets(layer) if f.stem not in done]
    print("targets:", len(files), flush=True)

    series_block = "\n".join("- " + s for s in series_names)
    PROMPTS = {"works": PROMPT_W, "entities": PROMPT_E.format(SERIES=series_block),
               "allusion": PROMPT_A, "topics": PROMPT_T.format(SERIES=series_block)}
    prompt = PROMPTS[layer]

    n_batch = 0
    for i0 in range(0, len(files), BATCH):
        if n_batch >= args.max:
            break
        grp = files[i0:i0 + BATCH]
        blocks = []
        metas = []
        for i, f in enumerate(grp, 1):
            s = f.read_text(encoding="utf-8", errors="ignore")
            head = s[:600]
            title = fm_get("title", head) or f.stem
            wd = re.search(r'^- 話題: (.+)$', s, re.M)
            cands = []
            text_hay = norm(title + " " + (wd.group(1) if wd else "") + " " + body_excerpt(s, 200))
            for k in ent_keys:
                if len(k) >= 3 and k in text_hay:
                    cands.append(ent[k])
                    if len(cands) >= 3:
                        break
            meta = {"slug": f.stem, "title": title}
            blk = f"### {i}\ntitle: {title}\n"
            if layer == "works":
                blk += "話題: " + (wd.group(1)[:120] if wd else "—") + "\n"
                blk += "主語候補: " + ("、".join(cands) if cands else "なし") + "\n"
            elif layer == "entities":
                blk += f'type: {fm_get("type", head)} subtype: {fm_get("subtype", head)}\n'
                blk += "series候補: " + ("、".join(cands[:2]) if cands else "なし") + "\n"
            blk += "本文: " + body_excerpt(s)
            blocks.append(blk)
            metas.append(meta)
        body = prompt + "\n\n".join(blocks)
        out = ""
        for attempt in range(4):
            try:
                out = call_llm(body)
                if out.strip():
                    break
            except Exception as e:
                print("call fail:", e, flush=True)
            time.sleep(5 * (2 ** attempt))
        rows = {}
        for ln in out.splitlines():
            ln = ln.strip()
            m = re.match(r'^\[?\s*(\d+)\s*\]?\s*[|｜]\s*(.+)$', ln)
            if not m:
                continue
            idx = int(m.group(1))
            if 1 <= idx <= len(metas):
                rows[idx] = m.group(2).strip()
        recs = []
        for i, meta in enumerate(metas, 1):
            raw = rows.get(i, "")
            rec = {"slug": meta["slug"], "title": meta["title"]}
            if layer == "works":
                sub, _, l2 = raw.partition("|")
                sub = sub.strip().strip("「」『』")
                l2 = l2.strip().strip("。")
                rec["subject_raw"] = sub
                rec["l2"] = l2 if l2 in L2_VOCAB else ""
                sk = norm(sub)
                rec["subject"] = ent.get(sk, "")
                if not rec["subject"] and sub and sub not in ("無", "なし", "None", "none"):
                    for k in ent_keys:
                        if len(k) >= 3 and (k in sk):
                            rec["subject"] = ent[k]
                            break
            elif layer in ("entities", "topics"):
                s = raw.split("|")[0].strip()
                rec["series"] = s if s in series_names else ""
            else:
                t = raw.split("|")[0].strip().strip("「」『』")
                rec["target"] = t if 2 <= len(t) <= 30 else ""
            recs.append(rec)
        with ledger.open("a", encoding="utf-8") as fh:
            for rec in recs:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        n_batch += 1
        if n_batch % 25 == 0:
            print(f"{layer} batch {n_batch} done (processed {min(i0+BATCH, len(files))}/{len(files)})", flush=True)
    print(f"LAYER_DONE {layer} batches={n_batch}", flush=True)

if __name__ == "__main__":
    main()
