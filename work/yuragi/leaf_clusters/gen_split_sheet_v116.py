# -*- coding: utf-8 -*-
"""gen_split_sheet: over20 葉 1 葉 (argv1)の裁定シート（ovf 形式）生成。"""
import json, sys
from collections import Counter
from pathlib import Path

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
LC = W / "work/yuragi/leaf_clusters"
MAP = json.loads((W / "work/yuragi/system_index/system_map.json").read_text(encoding="utf-8"))
LEAF = sys.argv[1] if len(sys.argv)>1 else "人物/キュトス世界/姉妹"

def excerpt(page, lim=600):
    for base in (SITE / "subjects", SITE / "old"):
        p = base / page
        if p.exists():
            t = p.read_text(encoding="utf-8", errors="replace")
            return t[:lim]
    return "(抜粋取得不能)"

pages = [p for p, l in MAP.items() if l == LEAF]
lc = Counter(MAP.values())
axis = "/".join(LEAF.split("/")[:2])
sibs = sorted([(c, k) for k, c in lc.items() if k.startswith(axis + "/") and k != LEAF and 2 <= c <= 18], reverse=True)
out = []
out.append("# split 裁定シート 01（対象葉: %s・このブロック %d 件）" % (LEAF, len(pages)))
out.append("")
out.append("## 対象葉の現行メンバー（%d 件・満杯=20、20 超はゲート違反）" % len(pages))
for p in pages:
    out.append("- %s" % p.rsplit("/", 1)[-1].rsplit(".", 1)[0])
out.append("")
out.append("## 兄弟葉一覧（同軸 %s・束合先候補・件数 20 未満のみ有効）" % axis)
for c, k in sibs:
    out.append("- %s (%d)" % (k.split("/")[-1], c))
out.append("")
out.append("## 裁定対象ページ（抜粋 600 字）")
for p in pages:
    out.append("### %s [現葉: %s]" % (p, LEAF))
    out.append(" " + excerpt(p).replace("\n", " ")[:600])
    out.append("")
(LC / "ovf_split_sheet_01.md").write_text("\n".join(out), encoding="utf-8")
print("SPLIT_SHEET pages=%d sibs=%d file=ovf_split_sheet_01.md" % (len(pages), len(sibs)))
