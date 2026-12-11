#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""summarize_allusion_flow.py — A1 完走集計: A0 暫定値 + flow.jsonl 最終判定（last-wins）で
最終 keep/merge/drop 分布を summary_final.json に出す（決定論、LLM 不使用）。
judge_fail（A1 未判定）は A0 値を最終として保持し件数に separate 計上（回収対象として数える）。
"""
import json
import time
from collections import Counter
from pathlib import Path

W = Path(r"C:\Users\d5dx\Downloads\Code\AllusionistWiki_work")
DATA = W / "work" / "yuragi" / "newwiki" / "allusion_value"


def jl(fp):
    rows = []
    if not Path(fp).is_file():
        return rows
    with open(fp, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                try:
                    rows.append(json.loads(ln))
                except Exception:
                    pass
    return rows


def main():
    final = {}
    for rec in jl(DATA / "ae.jsonl"):
        v = rec.get("verdict")
        if v in ("keep", "merge", "drop"):
            final[rec["page"]] = {"final": v, "src": "A0", "note": rec.get("note", "")}
    n_flow = 0
    n_fail = 0
    for rec in jl(DATA / "flow.jsonl"):
        v = rec.get("final")
        if v in ("keep", "merge", "drop"):
            final[rec["page"]] = {"final": v, "src": "A1", "note": rec.get("note", "")}
            n_flow += 1
        elif v == "judge_fail":
            n_fail += 1  # A0 値を保持（回収対象）
    c = Counter(o["final"] for o in final.values())
    s = Counter(o["src"] for o in final.values())
    total = len(final)
    out = {
        "date": time.strftime("%Y-%m-%dT%H:%M"),
        "lane": "A1 最終判定集計（原文スレッド文脈付き再判定）",
        "total_pages": total,
        "flow_judged": n_flow,
        "judge_fail_kept_a0": n_fail,
        "final": dict(c),
        "src": dict(s),
        "ratios": {k: round(100.0 * n / total, 1) for k, n in c.items()} if total else {},
        "policy": "keep のみ new 版由来節の素材。merge は対象主題ページの由来 1 行。drop は new 版へ移さない。",
    }
    (DATA / "summary_final.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("SUMMARY_FINAL total=%d keep=%d merge=%d drop=%d flow_judged=%d judge_fail=%d" % (
        total, c.get("keep", 0), c.get("merge", 0), c.get("drop", 0), n_flow, n_fail))


if __name__ == "__main__":
    main()
