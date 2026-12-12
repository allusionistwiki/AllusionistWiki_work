# -*- coding: utf-8 -*-
"""Verify no_quotes increase cause: do short-name-admitted groups lack quotes?"""
import sys, io, json
sys.path.insert(0, r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/scripts")
import build_newwiki_subject_pages as gen

groups = gen.load_groups(0)
short = {}
for r in gen.jl(gen.SHORTLEDGER):
    nm = str(r.get("name", "")).strip()
    if r.get("subject") and gen.name_ok(nm):
        short[r["subject"]] = nm

led_keys = set()
for r in gen.jl(gen.L0QLEDGER):
    if r.get("subject"):
        led_keys.add(r["subject"])

def member_quotes(pages):
    n = 0
    seen = set()
    for spec in sorted(pages):
        face, _, fn = spec.partition("/")
        if face not in gen.FACES or not fn.endswith(".md"):
            continue
        p = gen.SITE / "content" / face / fn
        if not p.is_file():
            continue
        for q, uid, post in gen.parse_quotes(p.read_text(encoding="utf-8", errors="ignore")):
            if uid is None:
                continue
            nq = gen.norm(q)
            if nq not in gen.unit_text(uid):
                continue
            k = (uid, nq)
            if k in seen:
                continue
            seen.add(k)
            n += 1
    return n

sk_s, led_s, zero_member = 0, 0, 0
sample = 0
rows = []
for gk in sorted(short.keys()):
    if gk not in groups:
        continue
    sample += 1
    mq = member_quotes(groups[gk])
    if mq == 0:
        zero_member += 1
    if gk in led_keys:
        led_s += 1
    if sample <= 8:
        rows.append((gk, short[gk], mq, gk in led_keys))
print("short_name subjects in groups:", sample)
print("of those, member-quote count == 0:", zero_member)
print("of those, present in l0 ledger:", led_s)
for r in rows:
    print("sample:", r[0][:28], "|", r[1][:16], "member_q=", r[2], "in_ledger=", r[3])
