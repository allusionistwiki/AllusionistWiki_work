# -*- coding: utf-8 -*-
"""gen_stubborn_sheets.py — stubborn_groups.json の over20 葉ごとに裁定シートを生成。
現メンバー全件（stem＋先頭抜粋）＋同一軸の兄弟葉一覧（件数付き）を出力。
出力: work/yuragi/leaf_clusters/stub_sheet_<NN>.md（旧 stub_sheet_* は全削除）。
subagent 全件実読裁定（{page, full_leaf, reason}）の入力シートとして使う。"""
import json, re
from collections import Counter
from pathlib import Path

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
LC = W / "work/yuragi/system_index/leaf_clusters"
MAP = json.loads((W / "work/yuragi/system_index/system_map.json").read_text(encoding="utf-8"))
STUB = json.loads((LC / "stubborn_groups.json").read_text(encoding="utf-8"))

for old in LC.glob("stub_sheet_*.md"):
    old.unlink()

def excerpt(page, lim=500):
    # page: "face/name.md" 形式の system_map キー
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
    return "(page not found)"

lc = Counter(MAP.values())
sheets = []
for i, (leaf, titles) in enumerate(STUB["over20"].items()):
    axis = leaf.rsplit("/", 1)[0]
    sibs = [(k.rsplit("/", 1)[-1], c) for k, c in lc.items()
            if k.rsplit("/", 1)[0] == axis and k != leaf and c < 20]
    lines = [f"# STUB SHEET {i+1}: {leaf} ({lc[leaf]} pages)", ""]
    lines.append(f"## 同一軸の兄弟葉（束合先候補・件数・未满 20 のみ）")
    for nm, c in sorted(sibs, key=lambda x: -x[1])[:40]:
        lines.append(f"- {nm} ({c})")
    lines.append("")
    lines.append("## 現メンバー全件（移動対象）")
    # 葉の現メンバー ページキー
    bystem = {}
    for p, v in MAP.items():
        if v == leaf:
            stem = p.rsplit("/", 1)[-1][:-3]
            bystem[stem] = p
    for t in titles:
        pk = bystem.get(t, "(stem?)")
        lines.append(f"### {t}  [{pk}]")
        lines.append(excerpt(pk))
        lines.append("")
    fp = LC / f"stub_sheet_{i+1:02d}.md"
    fp.write_text("\n".join(lines), encoding="utf-8")
    sheets.append(str(fp))
    print("SHEET", fp, "pages", len(titles), "sibs", len(sibs))
print("STUB_SHEETS_DONE", len(sheets))
