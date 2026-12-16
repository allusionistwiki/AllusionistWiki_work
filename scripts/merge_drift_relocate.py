#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""merge_drift_relocate.py <presync_snapshot>

audit_leaf_drift.py --stats は leaf_relocate.json を「そのレーンの漂移台帳」で
**上書き**する（過去 tick で登録済みの未適用辺が消える）。本スクリプトは
--stats 実行前に撮ったスナップショットと現在の台帳の和集合を書き戻す
（同一ページは新台帳＝直近レーンの裁定を優先）。

使い: cp leaf_relocate.json leaf_relocate.json.presync_<ts>
      audit_leaf_drift.py --stats --ver <ver>
      merge_drift_relocate.py leaf_relocate.json.presync_<ts>
"""
import json
import sys
from pathlib import Path

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
REL = W / "work/yuragi/leaf_clusters/leaf_relocate.json"


def main():
    if len(sys.argv) < 2:
        print("USAGE: merge_drift_relocate.py <presync_snapshot>")
        return 1
    snap = Path(sys.argv[1])
    if not snap.exists():
        print("MERGE_SNAP_MISSING", snap)
        return 1
    old = json.loads(snap.read_text(encoding="utf-8"))
    cur = json.loads(REL.read_text(encoding="utf-8"))
    merged = dict(old)
    merged.update(cur)
    REL.write_text(json.dumps(merged, ensure_ascii=False, indent=1), encoding="utf-8")
    print("MERGE_RELOCATE old=%d new=%d merged=%d added_from_snap=%d",
          len(old), len(cur), len(merged), len(merged) - len(cur))
    print("MERGE_RELOCATE_OK merged=%d" % len(merged), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
