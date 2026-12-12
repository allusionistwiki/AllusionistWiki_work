"""gen_leaf_sheets.py — 葉ゲート残留裁定シート生成器（seq/split/single 3モード）。
使い方 (work repo 直下で):
  LEAF_SHEET_MODE=seq   python scripts/gen_leaf_sheets.py   # 連番葉 10葉/枚 (SEQ_RE ヒット葉)
  LEAF_SHEET_MODE=split python scripts/gen_leaf_sheets.py   # 20超葉 12ページ/ブロック
  LEAF_SHEET_MODE=single python scripts/gen_leaf_sheets.py  # 1件葉 9件/枚
出力: work/yuragi/leaf_clusters/<mode>_sheet_N.md。抜粋は site content/subjects→old→entities 探索順。
注意: 生成は現行 system_map ベース。apply 後に再計測→再生成（旧シート使い回し禁止）。"""
import json, collections, pathlib, re, sys, unicodedata

SITE = pathlib.Path("C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
MAP = pathlib.Path("work/yuragi/system_index/system_map.json")
OUT = pathlib.Path("work/yuragi/leaf_clusters")
SEQ_RE = re.compile(r"[（(]?\d{1,3}[)）]?$|・\d+$|^同系|YJ-T\d")

def excerpt(page, lim):
    for base in (SITE / "subjects", SITE / "old", SITE / "entities"):
        p = base / page
        if p.exists():
            try:
                t = p.read_text(encoding="utf-8")
            except Exception:
                continue
            t = re.sub(r"^---.*?---", "", t, flags=re.S)
            t = re.sub(r"\s+", " ", t)
            return unicodedata.normalize("NFKC", t[:lim])
    return ""

def main():
    mode = (sys.argv[1] if len(sys.argv) > 1 else "seq")
    m = json.load(open(MAP, encoding="utf-8"))
    leaf_pages = collections.defaultdict(list)
    for p, s in m.items():
        if isinstance(s, str):
            leaf_pages[s].append(p)
    if mode == "seq":
        groups = sorted([(s, ps) for s, ps in leaf_pages.items() if SEQ_RE.search(s.split("/")[-1])])
        per, n = 10, 0
        for ci in range(0, len(groups), per):
            n += 1
            lines = [f"# 連番葉 移設/改名 裁定シート SEQ-{n} (葉 {ci+1}-{ci+min(per, len(groups)-ci)})"]
            for leaf, pages in groups[ci:ci+per]:
                lines += ["", f"## 葉: {leaf} ({len(pages)} ページ)",
                          "- タイトル: " + " / ".join(p.split('/')[-1].removesuffix('.md') for p in pages[:20])]
                for p in pages[:2]:
                    e = excerpt(p, 300)
                    lines.append(f"- 抜粋[{p.split('/')[-1].removesuffix('.md')}]: {e}")
                    e2 = excerpt(p, 600)[300:]
                    if e2:
                        lines.append(f"- 抜粋2: {e2}")
                lines.append("- 裁定: [ ] 改名(提案葉名=主体系名2〜12字) [ ] 移設(既存葉パス) [ ] 維持")
            (OUT / f"seq_sheet_{n}.md").write_text("\n".join(lines), encoding="utf-8")
        print("SEQ_LEAVES:", len(groups), "SHEETS:", n)
    elif mode == "split":
        cnt = collections.Counter(v for v in m.values() if isinstance(v, str))
        over = sorted([(s, c) for s, c in cnt.items() if c > 20])
        items = [(leaf, ps) for leaf, c in over for ps in
                 [leaf_pages[leaf][i:i+12] for i in range(0, len(leaf_pages[leaf]), 12)]]
        per, n = 5, 0
        for ci in range(0, len(items), per):
            n += 1
            lines = [f"# 20超葉 分割シート SPLIT-{n}"]
            for leaf, ps in items[ci:ci+per]:
                lines.append("")
                lines.append(f"## 葉: {leaf} (全体 {cnt[leaf]} 件 / このシート {len(ps)} 件)")
                for p in ps:
                    t = p.split("/")[-1].removesuffix(".md")
                    lines.append(f"- {t}: {excerpt(p, 220)}")
                lines.append('- 裁定書式: 各行に 「-> 新葉名2〜12字(主体集団名)」※同一葉内はグループ化、1件グループ禁止')
            (OUT / f"split_sheet_{n}.md").write_text("\n".join(lines), encoding="utf-8")
        print("OVER_LEAVES:", len(over), "SHEETS:", n)
    else:  # single
        cnt = collections.Counter(v for v in m.values() if isinstance(v, str))
        singles = sorted([s for s, c in cnt.items() if c == 1])
        per, n = 9, 0
        for ci in range(0, len(singles), per):
            n += 1
            lines = [f"# 1件葉 吸収裁定シート SINGLE-{n} ({len(singles[ci:ci+per])} 件)"]
            for s in singles[ci:ci+per]:
                page = leaf_pages[s][0]
                lines += ["", f"## 葉: {s}", f"- ページ: {page}",
                          f"- 抜粋: {excerpt(page, 240)}",
                          "- 裁定書式: -> 吸収先葉名（同一 L1 配下の既存 20 未満葉名）または -> 新葉名"]
            (OUT / f"single_sheet_{n}.md").write_text("\n".join(lines), encoding="utf-8")
        print("SINGLES:", len(singles), "SHEETS:", n)

main()
