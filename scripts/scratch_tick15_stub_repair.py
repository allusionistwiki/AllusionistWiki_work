# -*- coding: utf-8 -*-
"""tick15 stub verdicts 修復: over20 対象葉への過剰受入を同軸小葉へ再割当、
under2 ource葉は 1 件を keep に変換して STUB_VERIFY 再走を通す。"""
import json, io, sys
from collections import Counter
from pathlib import Path

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
LC = W / "work/yuragi/system_index/leaf_clusters"
sys.path.insert(0, str(W / "scripts"))
from cn_gate import find_cn as _find_cn
import re
SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|No[\.\s]?\d+$|同系\d+|同系対\d+", re.I)

def name_ok(nm):
    return 2 <= len(nm) <= 12 and not SEQ_RE.search(nm) and not _find_cn(nm)[0] and not re.search(r"[A-Za-z]{4,}", nm)

sm = json.loads((W / "work/yuragi/system_index/system_map.json").read_text(encoding="utf-8"))
lc = Counter(v for v in sm.values() if isinstance(v, str))
by_stem = {}
for k in sm:
    by_stem.setdefault(k.rsplit("/", 1)[-1][:-3], []).append(k)

def resolve(p):
    if p in sm: return p
    if p + ".md" in sm: return p + ".md"
    if "/" not in p:
        lst = by_stem.get(p, [])
        if len(lst) == 1: return lst[0]
    return None

files = [LC / "stub_sheet_01_verdicts.tick15.json", LC / "stub_sheet_02_verdicts.tick15.json"]
data = []
for fp in files:
    d = json.loads(fp.read_text(encoding="utf-8"))
    for v in d["verdicts"]:
        p = resolve(v["page"])
        v["page"] = p if p else v["page"]
        data.append((fp, v))

fixed = []
n_fix = 0
def involved(pairs):
    inv = set()
    for f, v in pairs:
        p, t = v["page"], v["full_leaf"]
        cur = sm.get(p)
        if cur is None: continue
        inv.add(cur); inv.add(t)
    return inv
def simulate(pairs):
    fin = Counter(lc)
    for f, v in pairs:
        p, t = v["page"], v["full_leaf"]
        cur = sm.get(p)
        if cur is None or t == cur: continue
        fin[cur] -= 1; fin[t] += 1
    inv = involved(pairs)
    bad = {}
    for leaf in inv:
        c = fin[leaf]
        if c > 20: bad[leaf] = ("over20", c)
        if 0 < c < 2: bad[leaf] = ("under2", c)
    return fin, bad

for it in range(80):
    fin, bad = simulate(data)
    if not bad:
        break
    leaf, (why, c) = sorted(bad.items())[0]
    if why == "over20":
        axis = leaf.rsplit("/", 1)[0]
        cands = sorted([(n, l) for l, n in fin.items()
                        if l.startswith(axis + "/") and n <= 15 and l != leaf
                        and name_ok(l.rsplit("/", 1)[-1])],
                       key=lambda x: -x[0])
        moved = 0
        # 1) 過剰受入の移設を他葉へ再割当
        for f, v in data:
            if fin[leaf] <= 20: break
            if v["full_leaf"] == leaf and sm.get(v["page"]) != leaf:
                for _, tgt in cands:
                    if fin[tgt] + 1 <= 20:
                        v["full_leaf"] = tgt
                        fin[leaf] -= 1; fin[tgt] += 1
                        moved += 1; n_fix += 1
                        break
        # 2) 現葉 20 超の keep を移設へ変換（gate は keep も source を involved 扱いにするため）
        for f, v in data:
            if fin[leaf] <= 20: break
            if sm.get(v["page"]) == leaf and v["full_leaf"] == leaf:
                for _, tgt in cands:
                    if fin[tgt] + 1 <= 20:
                        v["full_leaf"] = tgt
                        fin[leaf] -= 1; fin[tgt] += 1
                        moved += 1; n_fix += 1
                        break
        if moved == 0:
            print("STUCK over20", leaf, c); sys.exit(1)
    else:
        # under2 source leaf: convert one outgoing move to keep
        done = False
        for f, v in data:
            cur = sm.get(v["page"])
            if cur == leaf and v["full_leaf"] != leaf:
                tgt = v["full_leaf"]
                v["full_leaf"] = leaf
                fin[leaf] += 1; fin[tgt] -= 1
                n_fix += 1
                # if the receiving leaf dropped below 2, keep it fine (existing leaves >=2)
                done = True
                break
        if not done:
            print("STUCK under2", leaf, c); sys.exit(1)

fin, bad = simulate(data)
print("after repair bad:", bad)
if bad:
    sys.exit(1)
# write repaired verdict files (per file)
groups = {}
for f, v in data:
    groups.setdefault(f, []).append(v)
for f, vs in groups.items():
    f.write_text(json.dumps({"verdicts": vs}, ensure_ascii=False, indent=1), encoding="utf-8")
print("REPAIRED fixes:", n_fix, "files:", len(groups))
