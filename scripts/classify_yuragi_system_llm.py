#!/usr/bin/env python3
# -*- python -*-
"""classify_yuragi_system_llm.py — 神話体系軸 system: の LLM 全件実読判定レーン
  --layer works | entities | allusion | topics [--max N]
  台帳: work/yuragi/system_llm/<layer>.jsonl（追記・再開対応）
  各ページ本文を読み ドメイン/世界/主体グループ を判定。
"""
import argparse, json, re, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_yuragi_l1_gen import call_llm, jl, l0_paths, unit_dirs

CONTENT = Path("C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
DATA = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi/system_llm")
DATA.mkdir(exist_ok=True)
BATCH = 6
EXCERPT = 500

DOMAINS = ("世界観・宇宙論,宇宙論・創世,神格・信仰,人物,種族・生物,地理・場所,組織・勢力,"
           "物品・道具,技・武具,魔術・科学の仕組み,言語・文字,現象・出来事,劇中文献,"
           "物語・文学,概念・思想,生活・文化,メタ・創作活動,"
           "実世界参照・神話,実世界参照・文学,実世界参照・科学,実世界参照・歴史人物,"
           "実世界参照・地理,実世界参照・生活,実世界参照・ブランド,実世界参照・芸能,"
           "実世界参照・ゲーム,実世界参照・社会,実世界参照・社会言語").split(",")
WORLDS = ["キュトス世界", "言語魔術世界", "現代系", "メタ・コミュニティ", "横断・普遍"]

def fm_get(k, s):
    m = re.search(r'^%s: "?([^"\n]+)' % k, s, re.M)
    return m.group(1).strip() if m else ""

def body_excerpt(s, n=EXCERPT):
    b = re.sub(r'^---.*?---', '', s, count=1, flags=re.S)
    b = re.sub(r'\s+', ' ', b.strip())
    return b[:n]

PROMPT = """あなたは『ゆらぎの神話』の神話体系を整理する編集者です。各ページの実体本文を読み、その内容がゆらぎの神話体系のどこに属するかを判定してください。

ドメイン(domain): 次語彙から1つだけ:
""" + "、".join(DOMAINS) + """

世界(world): 次語彙から1つだけ:
""" + "、".join(WORLDS) + """

主体グループ(grp): ページ内容の中心となる語彙系譜を短く（2〜12字・例「キュトス71姉妹」「紀元槍」「魔法少女きゆら」「TCG要素」「アヴロノ(妖精)」「神話創世」「ポニー教」）。ページ名そのものが中心語彙ならページ名を使う。

判定規則:
- 内容で判定する。掲載場所・スレッド・文章形式（TCG 表・実況ログ・一人語・ログ引用）は根拠にしない。
- 表形式の中の語でも、内容が作中の地名・人物・神格・物品の定義ならその作中ドメイン。
- TCG 遊戯要素そのもの（カード名・スキル名・数値台）は「メタ・創作活動」+ world「メタ・コミュニティ」。
- 実在の作品・神話・地名・学術概念・ブランドを参照するページは対応する「実世界参照・*」ドメイン。
- 作中世界の法則・世界構造・時代区分は「世界観・宇宙論」。宗教・神格は「神格・信仰」。
- 言語・文字・韻律は「言語・文字」。

出力形式（各ページ1行・厳守・他出力不要）:
番号|domain|world|grp

"""


def call_with_retry(prompt, tries=5):
    for i in range(tries):
        try:
            out = call_llm(prompt)
            if out and out.strip():
                return out
        except Exception as e:
            print("  llm retry", i, repr(e)[:90], flush=True)
        time.sleep(5 * (2 ** i))
    return ""

def parse_line(line):
    parts = [p.strip() for p in line.split("|")]
    if len(parts) < 3:
        return None
    d, w = parts[1], parts[2]
    grp = parts[3] if len(parts) > 3 else ""
    dd = next((x for x in DOMAINS if x in d or d in x), "")
    ww = next((x for x in WORLDS if x in w or w in x), "")
    if not dd:
        return None
    return {"domain": dd, "world": ww or "横断・普遍", "grp": grp}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--layer", required=True)
    ap.add_argument("--max", type=int, default=0)
    args = ap.parse_args()
    layer = args.layer
    layer_dir = {"works": "works", "entities": "entities",
                 "allusion": "allusion_entities", "topics": "topics"}[layer]
    ledger = DATA / (layer + ".jsonl")
    done = set()
    if ledger.is_file():
        for rec in jl(ledger):
            done.add(rec["page"])
    pages = sorted(p for p in (CONTENT / layer_dir).glob("*.md") if p.name not in done)
    if args.max:
        pages = pages[:args.max]
    print("target:", layer, "pages:", len(pages), "already:", len(done), flush=True)
    n_ok = n_fail = 0
    RAGX = None
    if __import__("os").environ.get("YJ_RAG") == "1":
        try:
            import sys as _sys
            _sys.path.insert(0, str(DATA.parent.parent.parent / "scripts"))
            from yuragi_rag import RagIndex
            RAGX = RagIndex.load()
            print("RAG evidence enabled", flush=True)
        except Exception as e:
            print("RAG disabled:", repr(e)[:80], flush=True)
    for bi in range(0, len(pages), BATCH):
        chunk = pages[bi:bi + BATCH]
        blocks = []
        for i, p in enumerate(chunk):
            s = p.read_text(encoding="utf-8", errors="ignore")
            blk = "### ページ %d: %s\ntype: %s\n本文: %s" % (
                i + 1, p.stem, fm_get("type", s[:600]), body_excerpt(s))
            if RAGX is not None:
                try:
                    rel = layer_dir + "/" + p.name
                    ev = RAGX.query(p.stem + " " + body_excerpt(s)[:300], kind="post", k=1)
                    if ev:
                        blk += "\n参考原文: [%0.3f] full/%s :: %s" % (
                            ev[0]["sim"],
                            ev[0].get("anchor", ev[0]["id"]).replace("full/", ""),
                            ev[0]["text"][:80])
                except Exception:
                    pass
            blocks.append(blk)
        out = call_with_retry(PROMPT + "\n".join(blocks))
        verdicts = {}
        for ln in out.splitlines():
            ln = ln.strip()
            m = re.match(r'^(\d+)\|', ln)
            if m:
                v = parse_line(ln)
                if v:
                    verdicts[int(m.group(1))] = v
        with ledger.open("a", encoding="utf-8") as fh:
            for i, p in enumerate(chunk):
                v = verdicts.get(i + 1)
                if v:
                    fh.write(json.dumps({"page": p.name, **v}, ensure_ascii=False) + "\n")
                    n_ok += 1
                else:
                    n_fail += 1
        print("batch %d/%d done ok=%d fail=%d" % (bi // BATCH + 1, (len(pages) + BATCH - 1) // BATCH, n_ok, n_fail), flush=True)
    print("LAYER_DONE", layer, "ok=%d fail=%d" % (n_ok, n_fail), flush=True)

if __name__ == "__main__":
    main()
