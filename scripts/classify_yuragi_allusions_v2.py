#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""allusion 側 大分類 v2 分類（TAXONOMY.md §3・AL_MAJORS 11 分類）。

対象: content/allusion_entities/*.md のうち frontmatter type が旧ラベル・その他。
入力: title + 本文先頭（usage/記述抜粋 ~300 字）+ 旧分類（参考）。
出力: work/yuragi/L1/runs/<ts>_l1rca/reclass_v2.jsonl
  {slug, type, subtype, note, model, ts, spec}
Strata 単一スロット直列（workers=1 既定）。checkpoint 同名 .progress.jsonl。
"""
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

OLD_LABELS = set(TX.AL_MAP.keys())


def prompt_batch(items):
    lines = ["大分類（AL_MAJORS・1 つだけ選択）: " + " / ".join(TX.AL_MAJORS),
             "旧→新 対応参考:",]
    for k, v in TX.AL_MAP.items():
        lines.append(f"  {k} → {v}")
    lines.append("判定基準: 対象が実世界の何に属するかで決める。"
                 "神話・宗教=神格/宗教/民俗。文学=古典・著作者・メディア原作。歴史・人物=史実の出来事・人物。"
                 "地理=実在地名・施設。科学・技術=概念/数理/技術。ゲーム・遊戯=ゲーム・カード・TRPG。"
                 "芸能=映像・音楽・美術。ブランド・商品=企業・商品。社会・制度=制度・機関・通貨。"
                 "生活=食物・日用品・風俗。迷うなら本文記述の主対象。不可なら 大分類=未判定。"
                 "作品・ゲーム・アニメ・芸能作品の名称は 文学/漫画・アニメ・メディア原作 または 芸能・ゲーム・遊戯（媒体対応）。" 
                 "R13 ゆらぎ作中で言及される実在の漫画・アニメ・特撮（王女プリンシパル、沙華錬、夢魅、犬薙、イヌナギ、機動戦士ガンダム等）は 芸能/映像 または 文学/漫画・アニメ・メディア原作 に分類すること。作中世界の用語と区別できない場合、実在作品への言及なら 323 芸能側を優先。ネット文化・実在サービスは ブランド・商品/ブランド・企業。大分類は提示済み列挙と逐語一致（略称禁止）。\n")
    lines.append("出力規定: 1 行 1 対象、`slug: 大分類|短メモ` 形式。番号・余文禁止。")
    lines.append("=== 対象一覧 ===")
    for it in items:
        lines.append(f"slug={it['slug']} title={it['title']} 旧分類={it['old']}\n本文抜粋: {it['peek']}")
    return "\n".join(lines)


def load_targets(limit, all_mode=False):
    out = []
    for p in sorted((CONTENT / "allusion_entities").glob("*.md")):
        t = p.read_text(encoding="utf-8", errors="replace")
        tm = re.search(r'title:\s*"([^"]*)"', t[:3000])
        ty = re.search(r'type:\s*"([^"]*)"', t[:3000])
        tyv = ty.group(1) if ty else ""
        if not all_mode and tyv and tyv in TX.AL_MAJORS:
            continue  # 新体系済み
        body = t[t.rfind("#"):] if "#" in t else t
        peek = body.strip().replace("\r\n", " ")[:280]
        out.append({"slug": p.stem, "title": tm.group(1) if tm else p.stem,
                    "old": tyv, "peek": peek})
        if len(out) >= limit:
            break
    return out


def parse_lines(resp, batch):
    got = {}
    for ln in resp.splitlines():
        ln = ln.strip().lstrip("0123456789. 、)（(")
        if ":" not in ln and "：" not in ln:
            continue
        key, rest = re.split(r"[:：]", ln, 1)[0], None
        parts = re.split(r"[:：]", ln, 1)
        rest = parts[1] if len(parts) > 1 else ""
        key = key.strip().strip('「」"\'')
        if key.startswith("slug="):
            key = key.split("=", 1)[1].strip()
        typ = rest.split("|")[0].strip()
        note = rest.split("|")[1].strip() if "|" in rest else ""
        if typ not in TX.AL_MAJORS:
            typ = "未判定"
        got[key] = {"type": typ, "subtype": "", "note": note}
    return got


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--batch", type=int, default=6)
    ap.add_argument("--slug-file", default="", help="1スラグ1行（repair レーン）")
    ap.add_argument("--all", action="store_true", help="新体系済みも再対象化")
    args = ap.parse_args()
    ts = dt.datetime.now().strftime("%Y%m%dT%H%M")
    run = L1 / "runs" / f"{ts}_l1rca"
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
    targets = [t for t in load_targets(args.limit, args.all) if t["slug"] not in done]
    if args.slug_file:
        want2 = {l.strip() for l in open(args.slug_file, encoding="utf-8") if l.strip()}
        targets = [t for t in load_targets(args.limit, True) if t["slug"] in want2]
    print(f"target={len(targets)} already_done={len(done)} run={run.name}", flush=True)
    batches = [targets[i:i + args.batch] for i in range(0, len(targets), args.batch)]
    for bi, b in enumerate(batches):
        resp = ""
        for attempt in range(3):
            try:
                resp = call_llm(prompt_batch(b), max_tokens=1200)
                if resp.strip():
                    break
            except Exception as e:
                print(f"batch {bi} attempt {attempt}: {type(e).__name__} {e}", flush=True)
        got = parse_lines(resp, b)
        stamp = dt.datetime.utcnow().isoformat()
        for it in b:
            g = got.get(it["slug"], {"type": "未判定", "subtype": "", "note": "no-line"})
            rec = {"slug": it["slug"], "type": g["type"], "subtype": g["subtype"],
                   "note": g["note"], "model": CFG["model"], "ts": stamp,
                   "spec": "TAXONOMY.md v0.4 §3 AL v2"}
            with out_file.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            with prog.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"slug": it["slug"]}) + "\n")
        print(f"batch {bi + 1}/{len(batches)} done", flush=True)
    (run / "run.json").write_text(json.dumps({
        "run": run.name, "spec": "TAXONOMY.md v0.4 §3", "target": len(targets),
        "model": CFG["model"], "params": {"limit": args.limit, "batch": args.batch}},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print("DONE", run.name, flush=True)


if __name__ == "__main__":
    main()
