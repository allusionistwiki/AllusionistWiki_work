# -*- coding: utf-8 -*-
"""system 葉ゲートの機械検証: 連番葉 0・葉サイズ 2..20・ページ总数不変。
用法: python scripts/check_leaf_gate.py <expected_pages>
GATE_CLEAN / GATE_FAIL と印字、FAIL は exit 1。"""
import json, re, sys
from pathlib import Path
from collections import Counter

W = Path(__file__).resolve().parent.parent
SM = W / "work/yuragi/system_index/system_map.json"
SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|No[.\s]?\d+$|同系\d+|同系対\d+", re.I)

exp = int(sys.argv[1]) if len(sys.argv) > 1 else 0
sm = json.loads(SM.read_text(encoding="utf-8"))
lc = Counter(sm.values())
seq = [k for k in lc if SEQ_RE.search(k.split("/")[-1])]
sizes = sorted(lc.values())
bad = []
if len(sm) != exp:
    bad.append("pages=%d(exp %d)" % (len(sm), exp))
if seq:
    bad.append("seq_left=%d" % len(seq))
if sizes[0] < 2:
    bad.append("min=%d" % sizes[0])
if sizes[-1] > 20:
    bad.append("max=%d" % sizes[-1])
print("pages=%d leaves=%d min=%d max=%d seq_left=%d" % (len(sm), len(lc), sizes[0], sizes[-1], len(seq)), flush=True)
for k in seq[:20]:
    print("SEQLEAF", k, lc[k], flush=True)
if bad:
    print("GATE_FAIL " + " ".join(bad), flush=True)
    sys.exit(1)
print("GATE_CLEAN leaf 2..20 seq 0", flush=True)
