#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""merge_l0q_v113.py — v113 no_quotes re-harvest merge: prescan ledger + fresh scan ledger -> l0_quotes.jsonl (dedup)."""
import sys, json
sys.path.insert(0, r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/scripts")
import build_newwiki_subject_pages as gen

OUT = gen.OUTROOT / "l0_quotes.jsonl"
BAK = gen.OUTROOT / "l0_quotes.prescan.jsonl"

seen = set()
rows = []
for path in (BAK, OUT):
    n = 0
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        k = (r.get("subject"), gen.norm(str(r.get("quote", ""))))
        if k in seen:
            continue
        seen.add(k)
        rows.append(r)
        n += 1
tmp = OUT.with_suffix(".jsonl.tmp")
with tmp.open("w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
tmp.replace(OUT)
print("MERGE_DONE rows=%d unique=%d" % (len(rows), len(seen)), flush=True)
