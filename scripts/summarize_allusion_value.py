#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""summarize_allusion_value.py — A0 台帳の集計（new PLAN A0 完走後）。

read work/yuragi/newwiki/allusion_value/ae.jsonl（last-wins）→
keep/merge/drop 比率・merge 対象上位・judge_fail 数を summary.json へ書く。決定論（LLM 不使用）。
"""
import json
import time
from collections import Counter
from pathlib import Path

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
DATA = W / "work" / "yuragi" / "newwiki" / "allusion_value"
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")


def jl(fp: Path):
    rows = []
    if not fp.is_file():
        return rows
    with open(fp, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                rows.append(json.loads(ln))
            except Exception:
                pass
    return rows


def main():
    recs = {}
    for r in jl(DATA / "ae.jsonl"):
        recs[r["page"]] = r  # last-wins
    pages = sorted(p.name for p in (SITE / "content" / "allusion_entities").glob("*.md"))
    dist = Counter()
    merge_targets = Counter()
    for r in recs.values():
        v = r.get("verdict", "?")
        dist[v] += 1
        if v == "merge" and r.get("note"):
            merge_targets[r["note"].strip()] += 1
    total_pages = len(pages)
    judged = len(recs)
    summary = {
        "ts": time.time(),
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "face": "allusion_entities",
        "target_pages": total_pages,
        "judged_pages": judged,
        "coverage": round(judged / max(1, total_pages), 4),
        "verdict_counts": dict(dist),
        "verdict_ratio": {
            k: round(c / max(1, judged), 4) for k, c in dist.items()
        },
        "merge_targets_top50": merge_targets.most_common(50),
        "unjudged_pages": sorted(set(pages) - set(recs))[:200],
        "unjudged_count": len(set(pages) - set(recs)),
        "judge_fail_pages": sorted(p for p, r in recs.items() if r.get("verdict") == "judge_fail"),
    }
    (DATA / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("SUMMARY_WRITTEN", DATA / "summary.json", flush=True)
    print("judged=%d/%d coverage=%.4f" % (judged, total_pages, summary["coverage"]), flush=True)
    print("dist:", json.dumps(summary["verdict_counts"], ensure_ascii=False), flush=True)
    print("ratio:", json.dumps(summary["verdict_ratio"], ensure_ascii=False), flush=True)
    print("unjudged:", summary["unjudged_count"], "judge_fail:", len(summary["judge_fail_pages"]), flush=True)


if __name__ == "__main__":
    main()
