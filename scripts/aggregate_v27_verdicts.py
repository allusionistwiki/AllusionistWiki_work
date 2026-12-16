#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""aggregate_v27_verdicts.py — system 軸 実読監査（audit_<ver>_read_<lane>.json）の決定論集計。

入力: work/yuragi/system_index/audit_<VER>_read_<lane>.json（audit_v27_lanes.py 産出・lane 1..N）
出力: work/yuragi/system_index/audit_<VER>_summary.json + audit_<VER>_summary.md
  内容: 裁定内訳（ok/major/judge_fail）、major の cause 内訳、fix 提案先（L1/L2/L3）分布、
        judge_fail の id+page 一覧（再判定レーンの投入リスト）、major 件（配置是正対象）の一覧。
決定論のみ（LLM 不使用）。用法: python scripts/aggregate_v27_verdicts.py --ver v27
judge_fail は verdict 未確定なので再判定レーン（Strata）の投入対象として separate に数える。
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

BASE = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi")
OUT = BASE / "system_index"


def load_sheet_pages(ver):
    # 監査シート行番号 -> page（ページ名に空格を含む形 "ゲーテ (Johann ...).md" 対応）
    m = {}
    for lane in range(1, 10):
        f = OUT / ("audit_sheet_%s_%d.md" % (ver, lane))
        if not f.is_file():
            continue
        txt = f.read_text(encoding="utf-8")
        for mt in re.finditer(r"^## (\d+) (.+?\.md)(?= \||$)", txt, re.M):
            m[int(mt.group(1))] = mt.group(2).strip()
    return m


def load_rows(ver):
    rows = []
    for lane in range(1, 10):
        f = OUT / ("audit_%s_read_%d.json" % (ver, lane))
        if not f.is_file():
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            print("SKIP_CORRUPT %s" % f.name, flush=True)
            continue
        for r in data:
            r["_lane"] = lane
            rows.append(r)
        print("READ %s items=%d" % (f.name, len(data)), flush=True)
    # LLM 応答が page を_echo しないレーン用: シート行番号から決定論 backfill（恒久）
    pages = load_sheet_pages(ver)
    filled = 0
    for r in rows:
        if not r.get("page"):
            try:
                pg = pages.get(int(str(r.get("id"))))
            except (TypeError, ValueError):
                pg = None
            if pg:
                r["page"] = pg
                filled += 1
    if filled:
        print("PAGE_BACKFILL %d" % filled, flush=True)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ver", default="v27")
    a = ap.parse_args()

    rows = load_rows(a.ver)
    if not rows:
        print("NO_ROWS ver=%s" % a.ver)
        return 1

    verdicts = collections.Counter(r.get("verdict", "?") for r in rows)
    causes = collections.Counter(r.get("cause", "?") for r in rows if r.get("verdict") == "major")
    fix_targets = collections.Counter(r.get("fix", "") for r in rows if r.get("verdict") == "major")
    lanes = collections.Counter(r["_lane"] for r in rows)
    lane_verdicts = collections.defaultdict(collections.Counter)
    for r in rows:
        lane_verdicts[r["_lane"]][r.get("verdict", "?")] += 1

    majors = [r for r in rows if r.get("verdict") == "major"]
    judge_fails = [r for r in rows if r.get("verdict") == "judge_fail"]

    summary = {
        "ver": a.ver,
        "total": len(rows),
        "verdicts": dict(verdicts),
        "major_causes": dict(causes),
        "fix_targets": dict(fix_targets),
        "per_lane": {str(k): dict(v) for k, v in sorted(lane_verdicts.items())},
        "majors": majors,
        "judge_fail_ids": [{"id": r.get("id"), "lane": r["_lane"], "page": r.get("page")} for r in judge_fails],
        "notes": "major=配置是正対象（apply 側へ）, judge_fail=再判定レーン（Strata 直列）投入対象",
    }
    (OUT / ("audit_%s_summary.json" % a.ver)).write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")

    md = []
    md.append("# v 監査集計 %s（決定論・read lanes 合成）" % a.ver)
    md.append("")
    md.append("total=%d ok=%d major=%d judge_fail=%d" % (
        len(rows), verdicts.get("ok", 0), verdicts.get("major", 0), verdicts.get("judge_fail", 0)))
    md.append("")
    md.append("## レーン別")
    for lane in sorted(lane_verdicts):
        c = lane_verdicts[lane]
        md.append("- lane %d: total=%d ok=%d major=%d judge_fail=%d" % (
            lane, lanes[lane], c.get("ok", 0), c.get("major", 0), c.get("judge_fail", 0)))
    md.append("")
    md.append("## major cause 内訳")
    for k, v in causes.most_common():
        md.append("- %s: %d" % (k, v))
    md.append("")
    md.append("## 配置是正対象（major・fix 提案）")
    for r in majors:
        md.append("- lane%s id=%s %s → %s" % (r["_lane"], r.get("id"), r.get("page"), r.get("fix", "")))
    md.append("")
    md.append("## 再判定対象（judge_fail）")
    for r in judge_fails:
        md.append("- lane%s id=%s %s" % (r["_lane"], r.get("id"), r.get("page")))
    (OUT / ("audit_%s_summary.md" % a.ver)).write_text("\n".join(md) + "\n", encoding="utf-8")

    print("AGG_DONE ver=%s total=%d ok=%d major=%d judge_fail=%d causes=%s" % (
        a.ver, len(rows), verdicts.get("ok", 0), verdicts.get("major", 0),
        verdicts.get("judge_fail", 0), dict(causes)), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
