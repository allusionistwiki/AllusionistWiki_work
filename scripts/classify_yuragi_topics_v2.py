#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""topics 層 v2 分類（TAXONOMY.md §4・5 大分類）。

対象: content/topics/*.md（未分類）。title + 本文抜粋 → 大分類/小分類。
出力: work/yuragi/L1/runs/<ts>_l1rct/reclass_v2.jsonl
Strata 単一スロット直列。"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_yuragi_l1_gen import call_llm, CFG  # noqa: E402
import yuragi_taxonomy as TX  # noqa: E402

CONTENT = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
L1 = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi/L1")
TOPIC_MAJORS = ["出来事", "仕組み", "人物・存在", "世界観", "企画・活動"]


def prompt_batch(items):
    lines = ["大分類（1 つだけ選択）: " + " / ".join(TOPIC_MAJORS),
             "小分類の参考: 出来事=[戦争・争い, 事件, 儀式・祭り] 仕組み=[技術・魔法, 制度, 社会, 経済] "
             "人物・存在=[個人, 集団, 種族] 世界観=[宇宙・世界構造, 概念・思想] 企画・活動=[活動, 祭・催し]",
             "判定: 話題の中心が『起こったこと』=出来事、『その仕組み・技術・制度』=仕組み、"
             "R14 国家・組織・場所・物品・能力・武具そのもの（ダイワ帝国、納豆林、五重剋、電瞳、リハーサル、モナドリアクター、成体など）は topics の分類対象外=大分類 未判定（实体層語）。話題・概念・仕組みのみ分類する。\nR13 作中漫画・小説タイトル（491世小説、沙華錬シリーズ、第251世紀小説、雪魅シリーズ、犬薙シリーズ、彩雲戦記シリーズ）は 世界観設定ではなく作品タイトル=作品層対象。topics であれば 世界観/宇宙・世界構造 に含めず 大分類=未判定 とすること。\nR11 時代・時代区分の話題は 出来事（時代）。雑談・指示語・一般語のみの語は 未判定（分類対象外）で構わない。\n",
             "大分類・小分類は提示済み列挙と逐語一致（略称禁止）。",
             "『特定の人物・集団そのもの』=人物・存在、『世界の作り・根本概念』=世界観、"
             "『作中内外の営み（運動・コンテスト）』=企画・活動。不可なら 大分類=未判定。\n",
             "出力規定: 1 行 1 対象、`slug: 大分類/小分類|短メモ` 形式。余文禁止。",
             "=== 対象一覧 ==="]
    for it in items:
        lines.append(f"slug={it['slug']} title={it['title']}\n本文抜粋: {it['peek']}")
    return "\n".join(lines)


def load_topics(limit, all_mode=False):
    out = []
    for p in sorted((CONTENT / "topics").glob("*.md")):
        if p.stem == "index":
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        tm = re.search(r'title:\s*"([^"]+)"', t)
        ty = re.search(r'type:\s*"([^"]+)"', t)
        if not all_mode and ty and ty.group(1) in TOPIC_MAJORS:
            continue
        body = t[t.rfind("#"):] if "#" in t else t
        out.append({"slug": p.stem, "title": tm.group(1) if tm else p.stem,
                    "peek": body.strip().replace("\r\n", " ")[:260]})
        if len(out) >= limit:
            break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=500)
    ap.add_argument("--batch", type=int, default=6)
    ap.add_argument("--slug-file", default="", help="1スラグ1行（repair レーン）")
    ap.add_argument("--all", action="store_true", help="新体系済みも再対象化")
    args = ap.parse_args()
    ts = dt.datetime.now().strftime("%Y%m%dT%H%M")
    run = L1 / "runs" / f"{ts}_l1rct"
    run.mkdir(parents=True, exist_ok=True)
    out_file = run / "reclass_v2.jsonl"
    prog = run / ".progress.jsonl"
    done = set()
    if prog.exists():
        for l in prog.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(l)["slug"])
            except Exception:
                pass
    targets = [t for t in load_topics(args.limit, args.all) if t["slug"] not in done]
    if args.slug_file:
        want2 = {l.strip() for l in open(args.slug_file, encoding="utf-8") if l.strip()}
        targets = [t for t in load_topics(args.limit, True) if t["slug"] in want2]
    print(f"target={len(targets)} already_done={len(done)} run={run.name}", flush=True)
    batches = [targets[i:i + args.batch] for i in range(0, len(targets), args.batch)]
    for bi, b in enumerate(batches):
        resp = ""
        for attempt in range(3):
            try:
                resp = call_llm(prompt_batch(b), max_tokens=1400)
                if resp.strip():
                    break
            except Exception as e:
                print(f"batch {bi} attempt {attempt}: {type(e).__name__} {e}", flush=True)
        got = {}
        for ln in resp.splitlines():
            ln = ln.strip().lstrip("0123456789. 、)（(")
            sep = "：" if "：" in ln else ":"
            if sep not in ln:
                continue
            key, rest = ln.split(sep, 1)
            key = key.strip().strip('「」"\'')
            if key.startswith("slug="):
                key = key.split("=", 1)[1].strip()
            combo = rest.split("|")[0].strip()
            typ, sub = (combo.split("/") + [""])[:2]
            if typ not in TOPIC_MAJORS:
                typ, sub = "未判定", ""
            note = rest.split("|")[1].strip() if "|" in rest else ""
            got[key] = (typ, sub, note)
        stamp = dt.datetime.utcnow().isoformat()
        for it in b:
            typ, sub, note = got.get(it["slug"], ("未判定", "", "no-line"))
            rec = {"slug": it["slug"], "type": typ, "subtype": sub, "note": note,
                   "model": CFG["model"], "ts": stamp, "spec": "TAXONOMY.md v0.4 §4"}
            with out_file.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            with prog.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"slug": it["slug"]}) + "\n")
        print(f"batch {bi + 1}/{len(batches)} done", flush=True)
    (run / "run.json").write_text(json.dumps({
        "run": run.name, "spec": "TAXONOMY.md v0.2 §4", "target": len(targets),
        "model": CFG["model"]}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("DONE", run.name, flush=True)


if __name__ == "__main__":
    main()
