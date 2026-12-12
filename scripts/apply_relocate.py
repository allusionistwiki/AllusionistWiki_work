#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_relocate.py — leaf_relocate.json(page->target_leaf) の system_map への適用。
verdicts(権威台) に載るページはスキップ（verdict 階層追従）。葉ゲート 2..20 を
超過させる移動は行わず overflow キューへ残す。.bak 付き。"""
import json, re, shutil, sys, time
from pathlib import Path
from collections import Counter

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
SM = W / "work/yuragi/system_index/system_map.json"
LC = W / "work/yuragi/leaf_clusters"
VERD = W / "work/yuragi/system_verdicts.json"
REL = LC / "leaf_relocate.json"
SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|No[\.\s]?\d+$|同系\d+|同系対\d+", re.I)

def main():
    sm = json.loads(SM.read_text(encoding="utf-8"))
    rel = json.loads(REL.read_text(encoding="utf-8"))
    verd = json.loads(VERD.read_text(encoding="utf-8"))
    VERDED = set(verd)
    sizes = Counter(sm.values())
    ts = time.strftime("%Y%m%dT%H%M")
    bak = SM.with_name("system_map.json.bak_relocate_" + ts)
    shutil.copy2(SM, bak)
    moved = 0
    skipped_verdict = 0
    skipped_same = 0
    overflow = {}
    for page, tgt in rel.items():
        cur = sm.get(page)
        if cur is None:
            continue
        if cur == tgt:
            skipped_same += 1
            continue
        stem = page.rsplit("/", 1)[-1][:-3]
        if stem in VERDED or page in VERDED:
            skipped_verdict += 1
            continue
        if sizes[tgt] + 1 > 20:
            overflow[page] = tgt
            continue
        sm[page] = tgt
        sizes[cur] -= 1
        sizes[tgt] += 1
        moved += 1
    # min2 ゲート: 空葉になった元葉があれば同名 2 段目へは寄せない — 件数 0 の葉は map から消える（values 派生）のでそのまま
    SM.write_text(json.dumps(sm, ensure_ascii=False, indent=1), encoding="utf-8")
    (LC / "relocate_overflow.json").write_text(json.dumps(overflow, ensure_ascii=False, indent=1), encoding="utf-8")
    lc = Counter(sm.values())
    seq = [k for k in lc if SEQ_RE.search(k.split("/")[-1])]
    mins = min(lc.values()); maxs = max(lc.values())
    print("APPLY_RELOCATE moved=%d skipped_verdict=%d skipped_same=%d overflow=%d pages=%d leaves=%d min=%d max=%d seq=%d bak=%s" % (
        moved, skipped_verdict, skipped_same, len(overflow), len(sm), len(lc), mins, maxs, len(seq), bak.name), flush=True)
    ok = (mins >= 2 and maxs <= 20 and not seq)
    print("GATE_%s" % ("CLEAN" if ok else "FAIL"), flush=True)
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
