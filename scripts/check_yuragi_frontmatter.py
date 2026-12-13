#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_yuragi_frontmatter.py — publish 直後 pre-commit ゲート
site content 全 .md の frontmatter を yaml.safe_load 全量パース +
テンプレリテラル（Python 式がそのまま残った行）検出。
publish 書き出し途中（git add レース）で中間状態が混入する事故の検知。
0 なら PASS。
"""
import sys, io, re
from pathlib import Path
try:
    import yaml
except ImportError:
    sys.exit("NEED_PYYAML")

SITE = Path("C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
LIT = re.compile(r'" *\+ *str\(|str\(min\(|\+ *"）|\{\{|\{[a-z_]+\}')
# AliasRedirects は aliases 値をそのまま <alias>.html に書く → Windows FS 禁止文字は CI Full build を殺す
BAD_ALIAS = re.compile(r'^aliases:.*[<>|?*\\/]', re.M)
bad = []
n = 0
for f in SITE.rglob("*.md"):
    s = f.read_text(encoding="utf-8", errors="ignore")
    if not s.startswith("---"):
        continue
    n += 1
    end = s.find("\n---", 3)
    if end < 0:
        bad.append((str(f), "NO-FM-END"))
        continue
    fm = s[3:end]
    try:
        yaml.safe_load(fm)
    except Exception as e:
        bad.append((str(f), "YAML: %s" % str(e)[:80]))
        continue
    if LIT.search(fm):
        bad.append((str(f), "LITERAL-EXPR"))
        continue
    if BAD_ALIAS.search(fm):
        bad.append((str(f), "ALIAS-FILENAME-CHARS"))
print("checked", n)
for p, why in bad[:20]:
    print("BAD", p, why)
print("PASS" if not bad else "FAIL %d" % len(bad))
