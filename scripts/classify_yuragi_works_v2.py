#!/usr/bin/env python3
"""ゆらぎ創作記述 二階級分類 v2 — TAXONOMY.md §2 に従い works 層を 大分類/小分類 判定。

使い方: python scripts/classify_yuragi_works_v2.py [--limit N] [--workers 1]
  - 対象: content/works/*.md（frontmatter title/author/type 付き・冒頭逐語欄あり）。
  - 入力: title + 作者 + 旧 type（参考） + 冒頭原文（機械抽出・~260 字）。
  - 出力: work/yuragi/L1/runs/<ts>_l1rcw/reclass_v2.jsonl  1 行 1 作品:
      {slug, type, subtype, note, model, ts, spec}
  - checkpoint 同名 .progress.jsonl（resume 自動）。Strata 単一スロット直列（workers=1 既定）。
  - 旧 type が新旧問わず LLM が最判定で上書きする（決定論 map より後の run が優先）。
"""
import argparse
import datetime as dt
import json
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_yuragi_l1_gen import call_llm, CFG  # noqa: E402
import yuragi_taxonomy as TX  # noqa: E402

CONTENT = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
L1 = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi/L1")


def taxonomy_prompt():
    lines = ["大分類/小分類（この 1 組だけを出力）:"]
    for m, subs in TX.WORK_MAJORS.items():
        lines.append(f"- {m}: {' / '.join(subs)}")
    lines.append(
        "判定基準:\n"
        "- 物語=散文の創作（小説/短編/断片/逸話）。韻文=詩・短歌・格言・謎かけ・歌詞。\n"
        "- 設定資料=世界・人物・物品・ルール用語等の設定記述。伝承・記録=神話文体の創世・年代記・伝記・碑文。\n"
        "- 脚本=台本・劇形式。劇中作品文=物語世界の中に存在する創作物の文面（劇中 T カード文・劇中書物・劇中歌）。\n"
        "- メタ・議論=企画提案・システム考察・運営告知・販促募集・FAQ・随筆（作品世界の外の記述）。\n"
        "- 混合型は本文主体の形で。迷うなら内容に最も近い小分類、不可なら小分類=未判定。\n"
        "R9 実在の作品・ネット企画（実在ゲーム/実在放送/実在イベント参照）は メタ・議論。作中世界内の創作物のみ 劇中作品文・伝承・記録。\n"
        "R13 沙華錬（オザキアキラ）・夢魅（トリミキ）・犬薙/イヌナギ（実在テレビアニメ）は実在作品=文学/漫画・アニメ・メディア原作 または 芸能/映像。作中タイトル（第二五一世紀小説・第参五五夢魅小説・沙華錬千夜・彩雲戦記単行本・彩雲戦記全集）は劇中作品。\n"
        "type・小分類は提示済み列挙と逐語一致（区切り省略・略称禁止）。\n"
        "出力規定: 1 行 1 作品、`slug: 大分類/小分類|短メモ` 形式。余文・番号禁止。"
    )
    return "\n".join(lines)


def load_works(limit):
    out = []
    for p in sorted((CONTENT / "works").glob("*.md")):
        if p.stem == "index":
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        tm = re.search(r'title:\s*"([^"]+)"', t)
        ym = re.search(r'type:\s*"([^"]+)"', t)
        body = t
        mb = re.search(r"## 冒頭[^\n]*\n", t)
        if mb:
            body = t[mb.end():]
        head = body.strip().replace("\r\n", " ")[:260]
        out.append({"slug": p.stem, "title": tm.group(1) if tm else p.stem,
                    "old": ym.group(1) if ym else ""})
        out[-1]["peek"] = head
        if len(out) >= limit:
            break
    return out


def classify_batch(batch, prompt_head):
    parts = []
    for w in batch:
        parts.append(f"### {w['slug']}\n（題: {w['title']} ／ 旧ラベル参考: {w['old']}）\n{w['peek']}")
    resp = call_llm(prompt_head + "\n=== 作品（冒頭原文逐語） ===\n" + "\n\n".join(parts), max_tokens=2000)
    res = {}
    for ln in resp.splitlines():
        ln = ln.strip().lstrip("0123456789. 、)（(")
        sep = "：" if "：" in ln else ":"
        if sep not in ln:
            continue
        slug, rest = ln.split(sep, 1)
        slug = slug.strip().strip("「」『』\"'")
        combo = rest.split("|")[0].strip()
        rec = {"slug": slug, "type": "", "subtype": "", "note": ""}
        if "/" in combo:
            m0, s0 = combo.split("/", 1)
            rec["type"], rec["subtype"] = m0.strip(), s0.strip()
        else:
            rec["type"] = combo
        if "|" in rest:
            rec["note"] = rest.split("|", 1)[1].strip()[:120]
        res[slug] = rec
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=10**9)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--map-file", default="",
                    help="l1map run の mapped.jsonl。lane=llm の slug のみ対象化")
    ap.add_argument("--slug-file", default="", help="1スラグ1行。指定時はその slug のみ対象（repair レーン）")
    args = ap.parse_args()

    ts = dt.datetime.now().strftime("%Y%m%dT%H%M")
    run_dir = L1 / "runs" / f"{ts}_l1rcw"
    run_dir.mkdir(parents=True)
    prog = run_dir / ".progress.jsonl"

    done = set()
    if prog.exists():
        for l in prog.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(l)["slug"])
            except Exception:
                pass
    works = [w for w in load_works(args.limit) if w["slug"] not in done]
    if args.map_file:
        want = set()
        for l in open(args.map_file, encoding="utf-8"):
            try:
                r = json.loads(l)
                if r.get("layer") == "works" and r.get("lane") == "llm":
                    want.add(r["slug"])
            except Exception:
                pass
        works = [w for w in works if w["slug"] in want]
    if args.slug_file:
        want2 = {l.strip() for l in open(args.slug_file, encoding="utf-8") if l.strip()}
        works = [w for w in works if w["slug"] in want2]
    print(f"target={len(works)} already_done={len(done)} run={run_dir.name}", flush=True)
    if not works:
        return
    prompt_head = taxonomy_prompt()
    batches = [works[i:i + 8] for i in range(0, len(works), 8)]
    lock = threading.Lock()
    n_ok = 0

    def work(b):
        nonlocal n_ok
        res = classify_batch(b, prompt_head)
        with lock:
            with prog.open("a", encoding="utf-8") as f:
                for w in b:
                    rec = res.get(w["slug"])
                    if rec is None:
                        rec = {"slug": w["slug"], "type": "解析不能", "subtype": "", "note": "no-line"}
                    rec.update({"model": CFG["model"], "ts": dt.datetime.now().isoformat(),
                                "spec": "TAXONOMY.md v0.4"})
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    n_ok += 1
            print(f"batch {b[0]['slug']}..{b[-1]['slug']} ok={len(res)}/{len(b)}", flush=True)

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        list(ex.map(work, batches))

    (run_dir / "reclass_v2.jsonl").write_text(prog.read_text(encoding="utf-8"), encoding="utf-8")
    (run_dir / "run.json").write_text(json.dumps({
        "run_id": run_dir.name, "kind": "reclass-works-v2",
        "spec": "work/yuragi/TAXONOMY.md v0.4",
        "derived_from": "content/works frontmatter（publish 供給の写し・原文逐語欄使用）",
        "model": CFG["model"], "params": {"limit": args.limit, "batch": 8, "workers": args.workers},
        "items": n_ok, "started": ts,
        "next": "監査（サンプリング 400+・閾値 99%）→ 規則改修 → 範囲拡大",
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("DONE", run_dir.name, "items=", n_ok, flush=True)


if __name__ == "__main__":
    main()
