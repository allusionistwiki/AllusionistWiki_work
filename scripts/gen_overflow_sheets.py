# -*- coding: utf-8 -*-
"""gen_overflow_sheets.py — relocate_overflow.json（移動先葉が満杯で未適用ページ）の
裁定シート生成。対象葉ごとに現行メンバー（容量参照）＋兄弟葉一覧（束合先候補・件数付き）
＋ overflow ページ抜粋（600 字・subjects→old→entities フォールバック）を 25 件ブロックで出力。
出力: work/yuragi/leaf_clusters/ovf_sheet_<NN>.md（旧 ovf_sheet_* は全削除してから生成）。"""
import json, re, unicodedata
from collections import defaultdict
from pathlib import Path

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
LC = W / "work/yuragi/leaf_clusters"
MAP = json.loads((W / "work/yuragi/system_index/system_map.json").read_text(encoding="utf-8"))
OVF = json.loads((LC / "relocate_overflow.json").read_text(encoding="utf-8"))
BLOCK = 25

def excerpt(page, lim=600):
    for base in (SITE / "subjects", SITE / "old"):
        p = base / page
        if p.exists():
            try:
                t = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            t = re.sub(r"^---.*?---", "", t, flags=re.S)
            t = re.sub(r"\s+", " ", t)
            return unicodedata.normalize("NFKC", t[:lim])
    return "(no excerpt)"

by_target = defaultdict(list)
for page, tgt in OVF.items():
    by_target[tgt].append(page)

members = defaultdict(list)
for p, s in MAP.items():
    if isinstance(s, str):
        members[s].append(p)

# 対象葉を大きい順に、25 件ブロックのシートへ（対象葉はブロック内で完結させる）
plans = []
for tgt, pages in sorted(by_target.items(), key=lambda kv: -len(kv[1])):
    for i in range(0, len(pages), BLOCK):
        plans.append((tgt, pages[i:i + BLOCK]))

for old in LC.glob("ovf_sheet_*.md"):
    old.unlink()

n = 0
for ti, (tgt, pages) in enumerate(plans):
    n += 1
    L1L2 = "/".join(tgt.split("/")[:2])
    sibs = sorted((k for k in members if k.startswith(L1L2 + "/")),
                  key=lambda k: -len(members[k]))
    out = [
        "# overflow 裁定シート %02d（対象葉: %s・このブロック %d 件・葉全体 %d 件）" % (n, tgt, len(pages), len(by_target[tgt])),
        "",
        "## 対象葉の現行メンバー（%d 件・満杯=20、これ以上受入不可）" % len(members.get(tgt, [])),
        "\n".join("- " + p for p in members.get(tgt, [])[:25]),
        "",
        "## 兄弟葉一覧（同軸 %s・束合先候補・件数 20 未満のみ有効）" % L1L2,
        "\n".join("- %s (%d)" % (k.split("/")[-1], len(members[k])) for k in sibs if len(members[k]) < 20),
        "",
        "## 裁定対象ページ（抜粋 600 字）",
    ]
    for p in pages:
        title = p.rsplit("/", 1)[-1][:-3]
        out.append("### %s [現葉: %s]" % (p, MAP.get(p, "?")))
        out.append(excerpt(p))
        out.append("")
    (LC / ("ovf_sheet_%02d.md" % n)).write_text("\n".join(out), encoding="utf-8")

print("OVF_SHEETS sheets=%d blocks_pages=%d targets=%d" % (n, sum(len(p) for _, p in plans), len(by_target)))
