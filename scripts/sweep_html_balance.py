#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""sweep_html_balance.py — 非逐語面の素の html コメントマーカー不均衡の恒久 sweep。

scan_html_balance.py が検出する「`<!--` 数と `-->` 数が一致しないページ」から
素のコメントマーカーを全除去する（BBS/フォーラムマークアップ由来の孤立 `-->`/`<!--`）。
対象: YuragiWiki content/ の生成面（逐語層 full/ old/ units/ free/ flicker/ は対象外）
      + work subject_pages/runs 供給面。均衡ページは触らない（AUTO-GENERATED マーカーは保全）。
chain v129 恒久ゲートの前段: publish チェーンで HTML_IMBALANCE_FAIL が出たレーンの収束用。
launch: python scripts/sweep_html_balance.py  → SWEEP_HTML fixed=N / SWEEP_HTML_DONE
"""
import sys
from pathlib import Path

SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
CONTENT = SITE / "content"
VERB = ("full/", "old/", "units/", "free/", "flicker/")
SUPPLY = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi/newwiki/subject_pages/runs")


def sweep_dir(root: Path, verbative_prefixes=()):
    fixed = 0
    for p in root.rglob("*.md"):
        rel = p.relative_to(root).as_posix()
        if verbative_prefixes and rel.startswith(verbative_prefixes):
            continue
        t = p.read_text(encoding="utf-8", newline="", errors="replace")
        if t.count("<!--") == t.count("-->"):
            continue
        n_open, n_close = t.count("<!--"), t.count("-->")
        t2 = t.replace("<!--", "").replace("-->", "")
        if t2 == t:
            continue
        p.write_text(t2, encoding="utf-8", newline="")
        fixed += 1
        print("SWEEP_HTML %s (open=%d close=%d)" % (rel, n_open, n_close), flush=True)
    return fixed


def main():
    n = sweep_dir(CONTENT, VERB)
    n += sweep_dir(SUPPLY)
    print("SWEEP_HTML fixed=%d" % n, flush=True)
    print("SWEEP_HTML_DONE", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
