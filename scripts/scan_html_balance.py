#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""scan_html_balance.py — 非逐語面の素の html コメントマーカー不均衡スキャン（chain v129 恒久ゲート）。

YuragiWiki content/ の生成面（逐語層 full/ old/ units/ free/ flicker/ は対象外）で
`<!--` 数と `-->` 数の一致しないページを数える。1 件でも不均衡なら CI の
esbuild html パーサが goroutine deadlock で全滅するため公開直前 ABORT ゲートに使う。
出力: HTML_IMBALANCE <n> / HTML_IMBALANCE_OK"""
import sys
from pathlib import Path

SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
CONTENT = SITE / "content"
VERB = ("full/", "old/", "units/", "free/", "flicker/")
SUPPLY = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi/newwiki/subject_pages/runs")


def scan_dir(root: Path, verbative_prefixes=()):
    bad = []
    for p in root.rglob("*.md"):
        rel = p.relative_to(root).as_posix()
        if verbative_prefixes and rel.startswith(verbative_prefixes):
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        if t.count("<!--") != t.count("-->"):
            bad.append(rel)
    return bad


def main():
    bad_site = scan_dir(CONTENT, VERB)
    bad_runs = scan_dir(SUPPLY)
    n = len(bad_site) + len(bad_runs)
    for rel in (bad_site + bad_runs)[:20]:
        print("IMBAL", rel)
    print("HTML_IMBALANCE %d (site=%d supply_runs=%d)" % (n, len(bad_site), len(bad_runs)))
    if n:
        print("HTML_IMBALANCE_FAIL")
        return 1
    print("HTML_IMBALANCE_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
