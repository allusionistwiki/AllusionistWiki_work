# -*- coding: utf-8 -*-
"""apply_stubborn_verdicts.py — subagent 全件実読裁定（stub 2 葉）の機械ゲート検証と
manual_split.json への moves 登録。ゲート不合格は stub_reject.json へ。
Usage: python scripts/apply_stubborn_verdicts.py <verdicts1.json> <verdicts2.json>"""
import json, re, sys
from pathlib import Path
from collections import Counter

sys.path.insert(0, r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/scripts")
W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
LC = W / "work/yuragi/system_index/leaf_clusters"
SM = W / "work/yuragi/system_index/system_map.json"
SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|No[\.\s]?\d+$|同系\d+|同系対\d+", re.I)
try:
    from cn_gate import find_cn as _find_cn
    def has_cn(s): return bool(_find_cn(s)[0])
except Exception:
    def has_cn(s): return False

sysmap = json.loads(SM.read_text(encoding="utf-8"))
lc = Counter(sysmap.values())

def name_ok(nm):
    if not (2 <= len(nm) <= 12): return False
    if SEQ_RE.search(nm): return False
    if has_cn(nm): return False
    if re.search(r"[A-Za-z]{4,}", nm): return False
    return True

verdicts = []
for fp in sys.argv[1:]:
    d = json.loads(Path(fp).read_text(encoding="utf-8"))
    verdicts.extend(d["verdicts"])

# group by source leaf
src_pages = set()
by_src = {}
rejects = []
for v in verdicts:
    p = v["page"]
    cur = sysmap.get(p)
    if cur is None:
        rejects.append({**v, "why": "page not in system_map"}); continue
    tgt = v["full_leaf"]
    axis = cur.rsplit("/", 1)[0]
    tname = tgt.rsplit("/", 1)[-1]
    if tgt.rsplit("/", 1)[0] != axis:
        rejects.append({**v, "why": "axis mismatch " + cur}); continue
    if tgt != cur and not name_ok(tname):
        rejects.append({**v, "why": "name gate " + tname}); continue
    by_src.setdefault(cur, {})[p] = tgt
    src_pages.add(p)

# final counts
final = Counter(lc)
for cur, moves in by_src.items():
    for p, tgt in moves.items():
        if tgt != cur:
            final[cur] -= 1
            final[tgt] += 1
for leaf, c in final.items():
    if leaf in by_src or any(leaf in m.values() for m in by_src.values()):
        if c > 20:
            rejects.append({"page": "*", "full_leaf": leaf, "why": "over20 after apply: %d" % c})
        if c < 2:
            rejects.append({"page": "*", "full_leaf": leaf, "why": "under2 after apply: %d" % c})

if rejects:
    (LC / "stub_reject.json").write_text(json.dumps(rejects, ensure_ascii=False, indent=1), encoding="utf-8")
    print("REJECTS", len(rejects))
    for r in rejects[:20]:
        print("  REJ", r.get("page"), r.get("full_leaf"), r["why"])
    print("STUB_VERIFY_FAIL")
    sys.exit(1)

# register moves in manual_split.json
MP = LC / "manual_split.json"
man = json.loads(MP.read_text(encoding="utf-8")) if MP.is_file() else {"splits": {}, "moves": {}, "singles": {}}
man.setdefault("moves", {})
n = 0
for cur, moves in by_src.items():
    mm = man["moves"].setdefault(cur, {})
    for p, tgt in moves.items():
        if tgt == cur:
            continue
        stem = p.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        mm[stem] = tgt
        n += 1
MP.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
print("STUB_MOVES_REGISTERED", n, "leaves_final", {c: final[c] for cur, mv in by_src.items() for c in set(list(mv.values()) + [cur])})
print("STUB_VERIFY_OK")
