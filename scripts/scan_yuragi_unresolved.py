#!/usr/bin/env python
# YuragiWiki 公開面の未解決 wikilink 収束測定（linkfix 後ゲート）。
# スコープ: 生成面のみ（原文面 full/works/free/units は編集対象外 → 明文化して除外）。
# 有効対象: 全面の stem・面索引（ディレクトリ名 / index.md）・topics frontmatter term:。
# old/ 配下（退役面の移設先）も有効対象。出力は単行（チェーンが grep する）。
import sys
from pathlib import Path
import unicodedata as ud

S = Path(sys.argv[1] if len(sys.argv) > 1
         else "C:/Users/d5dx/Downloads/Code/YuragiWiki")
C = S / "content"
RAW = {"full", "works", "free", "units"}
RAW_REL = ("old/works",)


def in_raw(rel: str) -> bool:
    top = rel.split("/")[0]
    return top in RAW or rel.startswith(RAW_REL)


def norm(s: str) -> str:
    s = ud.normalize("NFKC", str(s)).lower()
    for ch in ("・", "：", ":", "/", "?", "！", " ", "　", "\\", "＆", "＃", "％", "_", "ー", "!"):
        s = s.replace(ch, "")
    return s


stems, dmap = set(), set()
for p in C.rglob("*.md"):
    stems.add(norm(p.stem))
    dmap.add(norm(p.relative_to(C).parent.as_posix()))
    dmap.add(norm(p.relative_to(C).as_posix()))
terms = set()
for td in (C / "topics", C / "old" / "topics"):
    if not td.is_dir():
        continue
    for f in td.glob("*.md"):
        t = f.read_text(encoding="utf-8", errors="replace")
        for ln in t.splitlines():
            s = ln.strip()
            if s.startswith("term:"):
                terms.add(norm(s.split(":", 1)[1].strip().strip('"')))
valid = stems | dmap | terms

pat = __import__("re").compile(r"(?<!\[)\[\[([^\[\]\n]+?)\]\]")
files = bad = 0
worst = {}
for p in C.rglob("*.md"):
    rel = p.relative_to(C).as_posix()
    if in_raw(rel):
        continue
    files += 1
    t = p.read_text(encoding="utf-8", errors="replace")
    for m in pat.finditer(t):
        tgt = m.group(1).split("|")[0].split("#")[0].strip()
        if not tgt:
            continue
        leaf = tgt.split("/")[-1]
        # 相対リンク（. .. を含む）はページ位置から解決して実在を直接確認
        if tgt.startswith("./") or tgt.startswith("../") or "/../" in tgt:
            rp = (p.parent / tgt).resolve()
            if rp.exists() or rp.with_suffix(".md").exists() or (rp / "index.md").exists():
                continue
        key = norm(leaf)
        if key in valid:
            continue
        bad += 1
        top = "/".join(tgt.split("/")[:-1]) or "."
        worst[top] = worst.get(top, 0) + 1
top = sorted(worst.items(), key=lambda kv: -kv[1])[:5]
print(f"UNRESOLVED_MEASURE files={files} unresolved={bad} top={top}")
