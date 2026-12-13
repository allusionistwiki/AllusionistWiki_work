# -*- coding: utf-8 -*-
"""apply_stubborn_verdicts.py — subagent 全件実読裁定（stub 2 葉）の機械ゲート検証と
manual_split.json への moves 登録。ゲート不合格は stub_reject.json へ。
Usage: python scripts/apply_stubborn_verdicts.py <verdicts1.json> <verdicts2.json>"""
import json, re, sys
from pathlib import Path
from collections import Counter

sys.path.insert(0, r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/scripts")
W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
ALLOWED_AXES = {"物語・文学", "人物", "神格・信仰", "地理・場所", "種族・生物", "組織・勢力",
                "技・武具", "魔術・科学の仕組み", "言語・文字", "概念・思想", "生活・文化",
                "世界観・宇宙論", "宇宙論・創世", "現象・出来事", "劇中文献", "劇中作品文",
                "メタ・創作活動", "実世界参照・生活", "実世界参照・社会", "実世界参照・ゲーム",
                "実世界参照・芸能", "実世界参照・科学", "実世界参照・神話", "実世界参照・歴史・人物",
                "実世界参照・地理", "実世界参照・ブランド"}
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
file_leaf_hints = []
forced_leaf = None
files = []
for a in sys.argv[1:]:
    if a.startswith("--leaf="):
        forced_leaf = a[7:]
    else:
        files.append(a)
sys.argv_files = files
for fp in files:
    d = json.loads(Path(fp).read_text(encoding="utf-8"))
    vs = d["verdicts"]
    verdicts.extend(vs)
    # leaf hint: majority leaf of exact-resolvable pages in this sheet
    from collections import Counter as _C
    leaves = _C(sysmap[x["page"]] for x in vs if x["page"] in sysmap)
    file_leaf_hints.append(leaves.most_common(1)[0][0] if leaves else None)
if forced_leaf:
    file_leaf_hints = [forced_leaf] * len(files)

# stem-only page keys -> unique sysmap key resolution
by_stem = {}
for k in sysmap:
    st = k.rsplit("/", 1)[-1][:-3]
    by_stem.setdefault(st, []).append(k)
leaf_stems = {}
for k, lv in sysmap.items():
    leaf_stems.setdefault(lv, {}).setdefault(k.rsplit("/", 1)[-1][:-3], k)

def resolve_key(p, hint_leaf=None):
    if p in sysmap:
        return p
    cand = None
    if p + ".md" in sysmap:
        cand = p + ".md"
    elif "/" not in p:
        lst = by_stem.get(p, [])
        if len(lst) == 1:
            cand = lst[0]
        elif hint_leaf and p in leaf_stems.get(hint_leaf, {}):
            cand = leaf_stems[hint_leaf][p]
        elif len(lst) > 1 and hint_leaf:
            inl = [k for k in lst if sysmap[k] == hint_leaf]
            if len(inl) == 1:
                cand = inl[0]
    return cand

# group by source leaf
src_pages = set()
by_src = {}
rejects = []
for vi, v in enumerate(verdicts):
    # find this verdict's file hint
    off = 0; hint = None
    for hi in range(len(files)):
        d2 = json.loads(Path(files[hi]).read_text(encoding="utf-8"))["verdicts"]
        if vi < off + len(d2):
            hint = file_leaf_hints[hi]; break
        off += len(d2)
    p = resolve_key(v["page"], hint)
    if p is None:
        rejects.append({**v, "why": "page not in system_map"}); continue
    v["page"] = p
    cur = sysmap[p]
    tgt = v["full_leaf"]
    axis = cur.rsplit("/", 1)[0] if "/" in cur else ""
    tname = tgt.rsplit("/", 1)[-1]
    if "/" not in tgt or tgt.rsplit("/", 1)[0] == "":
        rejects.append({**v, "why": "target has no axis " + tgt}); continue
    if axis and tgt.rsplit("/", 1)[0] != axis:
        rejects.append({**v, "why": "axis mismatch " + cur}); continue
    if not axis and tgt.split("/")[0] not in ALLOWED_AXES:
        rejects.append({**v, "why": "axis not ALLOWED " + tgt}); continue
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
        if c < 2 and not (c == 0 and leaf in by_src):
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
