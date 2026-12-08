# -*- coding: utf-8 -*-
"""Generated-surface audit gate: nested markdown-in-wikilink `[[..](` must be 0.

Scope: generated analysis surfaces only (the site content tree minus original-text
markup files).  Literal `[[..]]` inside full/works/allusions original text is the
author source markup and is excluded by design (skill link-integrity section).
Exit 0 when the count is 0, 1 otherwise.
"""
import re, sys, io
from pathlib import Path

SITE = Path("C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
PAT = re.compile(r"\[\[[^\]]*\]\(")

n = 0
hits = []
for f in SITE.rglob("*.md"):
    txt = io.open(f, encoding="utf-8", errors="replace").read()
    c = len(PAT.findall(txt))
    if c:
        n += c
        hits.append((str(f.relative_to(SITE)), c))
print("[nested-gate] count=%d files=%d" % (n, len(hits)))
for h in hits[:20]:
    print("  HIT", h[0], h[1])
sys.exit(0 if n == 0 else 1)
