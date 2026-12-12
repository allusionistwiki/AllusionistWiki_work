# -*- coding: utf-8 -*-
"""merge_rename_union.py — 複数 gen_seq_rename レーン（bad_rename/residual/tongkei）の
並走による system_map.json last-writer-wins レース修復。
RENAME 行の和集合（後のレーン優先）を system_map へ決定論適用し、
seq_rename.json / seq_rename_state.json を和集合で再焼く。冪等（既存適用分は no-op）。
"""
import json, re, sys
from pathlib import Path
from collections import Counter

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
TMP = Path(r"C:/Users/d5dx/AppData/Local/Temp")
SM = W / "work/yuragi/system_index/system_map.json"
LEAF = W / "work/yuragi/system_index/leaf_clusters"
MAPF = LEAF / "seq_rename.json"
STATE = LEAF / "seq_rename_state.json"
LOGS = [TMP / "bad_rename.log", TMP / "residual_rename.log", TMP / "tongkei_rename.log",
        TMP / "tongkei93.log", TMP / "seq_rename_full.log"]
SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|No[\.\s]?\d+$|同系\d+|同系対\d+", re.I)
ASCII_RE = re.compile(r"[A-Za-z]{4,}")

union = {}
# 1) 台帳（レーンが最後に書いたもの）を土台にする
if MAPF.is_file():
    union.update(json.loads(MAPF.read_text(encoding="utf-8")))
# 2) ログ順に上書き（後レーン優先）
nlog = 0
for lg in LOGS:
    if not lg.is_file():
        continue
    for line in lg.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line.startswith("RENAME "):
            continue
        m = re.match(r"RENAME (.+?) -> (.+)$", line)
        if not m:
            continue
        old, new = m.group(1).strip(), m.group(2).strip()
        if old and new and old != new:
            union[old] = new
            nlog += 1

def resolve(leaf, chain=None):
    seen = set()
    cur = leaf
    while cur in union and cur not in seen:
        seen.add(cur)
        cur = union[cur]
    return cur

sm = json.loads(SM.read_text(encoding="utf-8"))
changed = 0
for p, v in list(sm.items()):
    r = resolve(v)
    if r != v:
        sm[p] = r
        changed += 1
SM.write_text(json.dumps(sm, ensure_ascii=False, indent=1), encoding="utf-8")
MAPF.write_text(json.dumps(union, ensure_ascii=False, indent=1), encoding="utf-8")
STATE.write_text(json.dumps(union, ensure_ascii=False, indent=1), encoding="utf-8")

lc = Counter(sm.values())
seq = [k for k in lc if SEQ_RE.search(k.split("/")[-1])]
ascii_leaves = [k for k in lc if ASCII_RE.search(k.split("/")[-1])]
sizes = sorted(lc.values())
print("UNION entries=%d log_lines=%d map_changed=%d" % (len(union), nlog, changed), flush=True)
print("UNION pages=%d leaves=%d min=%d max=%d seq_left=%d ascii_leaves=%d", flush=True)
print("UNION pages=%d leaves=%d min=%d max=%d seq_left=%d ascii_leaves=%d" % (len(sm), len(lc), sizes[0], sizes[-1], len(seq), len(ascii_leaves)))
for k in ascii_leaves[:20]:
    print("ASCIILEAF", k, lc[k], flush=True)
