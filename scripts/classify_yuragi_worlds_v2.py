# -*- coding: utf-8 -*-
"""YuragiWiki 世界観軸 LLM 分類（TAXONOMY §7・第二分類軸の曖昧分）。

derive_yuragi_world.py の lane=llm 語（ユニット票が割れる語）を対象に、
世界観（キュトス世界/言語魔術世界/現代系/メタ・コミュニティ/横断・普遍）を
LLM で判定する。Strata 単一スロット直列（workers=1）。

出力: work/yuragi/L1/runs/<ts>_l1wl/world.jsonl
  {term, world, note, model, ts, spec}
使い方: python scripts/classify_yuragi_worlds_v2.py [--limit N] [--slug-file F] [--all]
"""
import argparse
import datetime as dt
import json
import re
import threading
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_yuragi_l1_gen import call_llm, jl, l0_paths, unit_dirs, term_context, CFG

WORK = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
L1 = WORK / "work/yuragi/L1"
CONTENT = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
RUNS = L1 / "runs"

WORLDS = ["キュトス世界", "言語魔術世界", "現代系", "メタ・コミュニティ", "横断・普遍"]

SPEC = "TAXONOMY.md §7 v0.1"
PROMPT = (
    "あなたは同人世界『創世のユラギ』設定集の分類担当です。"
    "各語が『どの世界の設定・記述・話題に属するか』を 5 択で判定しなさい。\n"
    "W1 キュトス世界: 主世界。パンゲオン、二大祖国、西側六カ国、北方帝国、71姉妹、"
    "飛来神群/魔路神群/紀神等の神群、ラナ信仰・竜神信仰・ルザナイ教、大航海時代、"
    "地底マレタ、猫の国、精霊・魔術体系、ケルデラン、天流石、星見の塔。\n"
    "W2 言語魔術世界: 言理の妖精語り系。アヴロノ、言語魔術師アレ、紀神生成、Dhiol・レックス等作中作品世界。\n"
    "W3 現代系: ゆらぎ市、私立ゆらぎ学園、魔法少女きゆら、現代日本舞台の物語。\n"
    "W4 メタ・コミュニティ: BBS 行事・実況・雑談・企画進行・参加者・参考文献・"
    "実在の作品/人物/サービスへの参照（キュトス設定として使わない限定）。\n"
    "W5 横断・普遍: 二重世界、世界の終わり等、特定世界に収まらない設定。\n"
    "規則: R1 複数の世界に現れる語は『主目的の』世界へ（設定記述が中心ならその世界、"
    "BBS 行事なら W4）。R2 実在参照は W4。R3 71姉妹・神群・大陸・国家は必ず W1。\n"
    "R4 一般語・記号のみは 判定不能。\n"
    "R5 高天原学園・高志・綾音・ゆらぎ市機関・特撮パロ（魔法少女きゆら系）は W3。"
    "言理語りの高天原都市物語（探偵・犯罪係・ニュース）は W2。\n"
    "R6 語が複数世界で使われる場合、定義・設定記述が存在する側を主目的として選ぶ。\n"
    "R8 TCG・チャット・実況セッション内の語でも、内容が作中世界の固有名詞（登場人物・国家・種族・場所・武具・神格・魔法）なら内容側の世界（W1/W2/W3）を優先。メタ・コミュニティ(W4)は創作活動そのもの・セッション概念・参加者・作者側言及のみ。\n" + "R7 形式（言理の妖精語り・sage・ログ引用）は世界の証拠ではない。内容がゆらぎ市・高天原・学園・現代都市生活なら W3、BBS 行事・実況なら W4 を優先。\n"
    "R8: TCG・チャット・実況セッション内の語でも、内容が作中世界の固有名詞（登場人物・国家・種族・場所・武具・神格・魔法）なら内容側の世界（キュトス世界/言語魔術世界/現代系）を優先。メタ・コミュニティは創作活動そのもの・セッション概念・参加者・作者側言及のみ。\n"
    "R8: TCG・チャット・実況セッション内の語でも、内容が作中世界の固有名詞（登場人物・国家・種族・場所・武具・神格・魔法）なら内容側の世界（キュトス世界/言語魔術世界/現代系）を優先。メタ・コミュニティは創作活動そのもの・セッション概念・参加者・作者側言及のみ。\n"
    "R9 TCG・チャット・実況セッションのデッキ・要素・スキル・アイテム表に載る語（効果文・数値・コストを持つ語）は W4。"
    "作中の物語・設定記述・神話・地名・神格として独立の定義が存在する語のみ内容側（W1/W2/W3）へ移す。"
    "迷うなら、その語が『セッションの玩戯要素として使われている』か『作中世界の記述対象であるか』を見よ。"
    "出力形式: 1 語 1 行で『語: 世界名 理由15字以内』。世界名は上記 5 択の正確な表記。\n"
)


def parse_line(line):
    line = line.strip().lstrip("0123456789. 、)（(「")
    # 行内の世界名を位置順で取り、その手前を term とする（「term: 世界名」形式の揺れ対策）
    hits = [(src_pos, cand) for cand in WORLDS for src_pos in [line.find(cand)] if src_pos >= 0]
    if not hits:
        return None
    pos, w = min(hits)
    term = line[:pos].rstrip(" :：「」『』\"'")
    rest = line[pos:]
    if not term:
        return None
    term = term.strip().strip("「」『』\"'")
    rest = rest.strip()
    if not term:
        return None
    return term, w, rest[:80]


def classify_batch(terms, udirs):
    ctxs = []
    for t in terms:
        tc = term_context(t, udirs)[:3]
        ctxs.append(f"### {t}\n" + "\n".join(tc))
    body = PROMPT + "\n".join(ctxs) + "\n\n語の一覧:\n" + "\n".join(f"- {t}" for t in terms)
    out = call_llm(body)
    res = {}
    for ln in out.splitlines():
        p = parse_line(ln)
        if not p:
            continue
        term, w, note = p
        if w in WORLDS:
            res[term] = (w, note)
    return res


def load_terms():
    terms = []
    for p in (CONTENT / "entities").glob("*.md"):
        if p.stem == "index":
            continue
        head = p.read_bytes()[:1500].decode("utf-8", "replace")
        tm = re.search(r'term: "([^"]+)"', head)
        terms.append(tm.group(1) if tm else p.stem)
    return terms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--slug-file", default="", help="1語1行（llm レーン repair 用）")
    ap.add_argument("--all", action="store_true", help="--slug-file をそのまま全対象化")
    args = ap.parse_args()

    ts = dt.datetime.now().strftime("%Y%m%dT%H%M")
    run_dir = RUNS / f"{ts}_l1wl"
    run_dir.mkdir(parents=True, exist_ok=True)
    out_path = run_dir / "world.jsonl"
    prog = run_dir / ".progress.jsonl"

    done = set()
    if prog.exists():
        for l in prog.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(l)["term"])
            except Exception:
                pass

    if args.slug_file:
        terms = [l.strip() for l in open(args.slug_file, encoding="utf-8") if l.strip()]
    else:
        # llm lane targets from latest derive run
        cands = [d for d in RUNS.iterdir() if d.is_dir() and d.name.endswith("_l1wd")]
        want = set()
        for d in sorted(cands):
            f = d / "world.jsonl"
            if f.exists():
                for r in jl(f):
                    if r.get("lane") == "llm":
                        want.add(r["term"])
        allterms = load_terms()
        terms = [t for t in allterms if t in want]
    terms = [t for t in terms if t not in done]
    terms = terms[: args.limit]
    print(f"target={len(terms)} run={run_dir.name}", flush=True)
    if not terms:
        return

    latest, _s = l0_paths()
    udirs = unit_dirs(latest)
    model = CFG["model"]
    batches = [terms[i:i + 6] for i in range(0, len(terms), 6)]
    lock = threading.Lock()

    def work(b):
        res = classify_batch(b, udirs)
        stamp = dt.datetime.now(dt.timezone.utc).isoformat()
        with lock:
            with out_path.open("a", encoding="utf-8") as f:
                for t in b:
                    w, note = res.get(t, ("", "parse fail"))
                    row = {"term": t, "world": w, "note": note,
                           "model": model, "ts": stamp, "spec": SPEC}
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
            with prog.open("a", encoding="utf-8") as fp:
                for t in b:
                    fp.write(json.dumps({"term": t}) + "\n")

    for i, b in enumerate(batches):
        work(b)
        print(f"batch {i+1}/{len(batches)} done", flush=True)
    (run_dir / "run.json").write_text(json.dumps(
        {"run": run_dir.name, "kind": "l1wl", "target": len(terms), "model": model},
        ensure_ascii=False), encoding="utf-8")
    print(f"DONE {run_dir.name}", flush=True)


if __name__ == "__main__":
    main()
