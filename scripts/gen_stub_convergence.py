# -*- coding: utf-8 -*-
"""gen_stub_convergence.py — 葉収束シート生成（現 system_map 直 scan）。
対象: over20 葉 + 連番(SEQ)葉 + 単一葉 + 軸なし葉（split_v98 型単一segment葉）。
葉ごとに現メンバー全件（stem＋抜粋）＋同一軸の兄弟葉一覧（件数・未满20のみ）。
軸なし葉には ALLOWED 軸一覧を付与。subagent 全件実読裁定 {page, full_leaf, reason} 入力。30 件ブロック分割。
出力: leaf_clusters/stub_sheet_<NN>.md + stub_manifest.json（旧 stub_sheet_* / manifest は全削除）。"""
import json, re
from collections import Counter
from pathlib import Path

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
LC = W / "work/yuragi/system_index/leaf_clusters"
MAP = json.loads((W / "work/yuragi/system_index/system_map.json").read_text(encoding="utf-8"))
SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|No[\.\s]?\d+$|同系\d+|同系対\d+", re.I)
ALLOWED = ["物語・文学", "人物", "神格・信仰", "地理・場所", "種族・生物", "組織・勢力",
           "技・武具", "魔術・科学の仕組み", "言語・文字", "概念・思想", "生活・文化",
           "世界観・宇宙論", "宇宙論・創世", "現象・出来事", "劇中文献", "劇中作品文",
           "メタ・創作活動", "実世界参照・生活", "実世界参照・社会", "実世界参照・ゲーム",
           "実世界参照・芸能", "実世界参照・科学", "実世界参照・神話", "実世界参照・歴史・人物",
           "実世界参照・地理", "実世界参照・ブランド"]
BLOCK = 30

for old in LC.glob("stub_sheet_*.md"):
    old.unlink()
(LC / "stub_manifest.json").unlink(missing_ok=True)

def excerpt(page, lim=450):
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
targets = []
for leaf, c in lc.items():
    nm = leaf.split("/")[-1]
    kind = None
    if SEQ_RE.search(nm):
        kind = "SEQ"
    elif c > 20:
        kind = "OVER"
    elif c < 2:
        kind = "SINGLE"
    elif len(leaf.split("/")) < 3:
        kind = "AXISLESS"
    if kind:
        targets.append((kind, leaf, c))
targets.sort(key=lambda x: -x[2])

manifest = []
sheet_id = 0
for kind, leaf, c in targets:
    parts = leaf.split("/")
    axis = "/".join(parts[:-1]) if len(parts) >= 2 else ""
    pages = sorted(p for p, v in MAP.items() if v == leaf)
    blocks = [pages[i:i + BLOCK] for i in range(0, len(pages), BLOCK)]
    for bi, blk in enumerate(blocks):
        sheet_id += 1
        sibs = [(k.rsplit("/", 1)[0], k.rsplit("/", 1)[-1], n) for k, n in lc.items()
                if (k.rsplit("/", 1)[0] == axis) and k != leaf and n < 20 and not SEQ_RE.search(k.rsplit("/", 1)[-1])]
        lines = [f"# STUB SHEET {sheet_id:02d} [{kind}] leaf={leaf} (leaf total {c}, this block {len(blk)})", ""]
        if axis:
            lines.append(f"## 同一軸（{axis}）の兄弟葉（束合先候補・未满20のみ・件数順）")
            for ax, nm2, n in sorted(sibs, key=lambda x: -x[2])[:40]:
                lines.append(f"- {nm2} ({n})")
        else:
            lines.append("## この葉は軸なし（単一segment）。full_leaf は ALLOWED 軸 + 主体系葉名 2..12字 の 3 段パスで割り当てること。")
            lines.append("## ALLOWED 第一軸: " + "、".join(ALLOWED))
        lines.append("")
        lines.append(f"## ページ一覧（block {bi+1}/{len(blocks)}）")
        for pk in blk:
            stem = pk.rsplit("/", 1)[-1][:-3]
            lines.append(f"### {stem}  [{pk}]")
            lines.append(excerpt(pk))
            lines.append("")
        fp = LC / f"stub_sheet_{sheet_id:02d}.md"
        fp.write_text("\n".join(lines), encoding="utf-8")
        manifest.append({"sheet": sheet_id, "kind": kind, "leaf": leaf,
                         "axis": axis, "leaf_total": c, "block": bi + 1,
                         "blocks_total": len(blocks), "pages": len(blk)})
(LC / "stub_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
print("STUB_TARGETS", len(targets), "SHEETS", sheet_id)
for m in manifest:
    print("SHEET", m["sheet"], m["kind"], m["pages"], m["leaf"][:60])
print("STUB_SHEETS_DONE")
