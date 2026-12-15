# -*- coding: utf-8 -*-
"""gen_badleaf_sheets.py — scan_bad_leaf_names の generic 葉裁定シート生成。
葉ごとに現メンバー（stem＋抜粋 300 字）＋同一軸の兄弟葉（件数 20 未満）。
subagent 裁定 {leaf, action rename|relocate, new_leaf, [{page, relocate_to}], note} 用。
出力: work/yuragi/leaf_clusters/bad_sheet_N.md（旧 bad_sheet_* 全削除）"""
import json, re, unicodedata
from collections import Counter
from pathlib import Path

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
LC = W / "work/yuragi/leaf_clusters"
MAP = json.loads((W / "work/yuragi/system_index/system_map.json").read_text(encoding="utf-8"))

GEN = re.compile(r"無題$|^作品$|^人物$|^雑多$")
lc = Counter(MAP.values())
bad_leaves = [l for l, n in lc.items() if GEN.search(l.split("/")[-1])]

def excerpt(page, lim=300):
    for base in (SITE / "subjects", SITE / "old", SITE):
        p = base / page
        if p.exists():
            try:
                t = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            t = re.sub(r"^---.*?---", "", t, count=1, flags=re.S)
            t = re.sub(r"\s+", " ", t).strip()
            return t[:lim]
    return "(no excerpt)"

for old in LC.glob("bad_sheet_*.md"):
    old.unlink()

n = 0
for leaf0 in bad_leaves:
    axis0 = leaf0.rsplit("/", 1)[0]
n = 1
out = LC / "bad_sheet_1.md"
body = ["# BADLEAF 裁定シート 1（対象葉 %d 件）" % len(bad_leaves), ""]
for leaf in bad_leaves:
    pages = [p for p, s in MAP.items() if s == leaf]
    axis = leaf.rsplit("/", 1)[0]
    sibs = [(l.rsplit("/",1)[-1], c) for l, c in lc.items() if l.startswith(axis + "/") and 2 <= c <= 19]
    sibs.sort(key=lambda x: -x[1])
    body.append("## 葉: %s（%d 件）" % (leaf, len(pages)))
    body.append("")
    for p in pages:
        stem = p.rsplit("/", 1)[-1][:-3]
        body.append("### %s  [%s]" % (stem, p))
        body.append(excerpt(p))
        body.append("")
    body.append("### 兄弟葉（同軸 %s/ 配下・受入先候補・現件数 2..19 の実在葉のみ）" % axis)
    body.append("、".join("%s(%d)" % (nm, c) for nm, c in sibs[:40]))
    body.append("")
out.write_text("\n".join(body), encoding="utf-8")

print("BAD_SHEETS files=%d leaves=%d pages=%d" % (n, len(bad_leaves), sum(lc[l] for l in bad_leaves)))
for leaf in bad_leaves:
    axis = leaf.rsplit("/", 1)[0]
    ns = len([1 for ll, c in lc.items() if ll.startswith(axis + "/") and 2 <= c <= 19])
    print("leaf", leaf, lc[leaf], "sibs2_19:", ns)
