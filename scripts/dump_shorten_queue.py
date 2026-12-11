#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""dump_shorten_queue.py — subject_name_reject 群の略称裁定キュー生成（決定論・非 Strata）。

生成器と同じ disp 選択ロジックを再現し、short_name でも name_ok を通らない群を
data/shorten_queue.jsonl に列挙する（LLM 略称裁定レーンの入力）。
各行: {"subject":<gkey>,"candidates":[面 stem 群],"definition":<定義文 120 字>}
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_newwiki_subject_pages as gen

OUT = Path(__file__).resolve().parent.parent / "data" / "shorten_queue.jsonl"


def main():
    groups = gen.load_groups(0)
    rows = []
    for gkey, pages in sorted(groups.items()):
        disp = None
        for spec in pages:
            stem = spec.rsplit("/", 1)[-1][:-3]
            if gen.name_ok(stem):
                disp = stem
                break
        if disp is None:
            disp = sorted(pages, key=len)[0].rsplit("/", 1)[-1][:-3]
        if gen.name_ok(disp):
            continue
        cand = None
        for spec in pages:
            sn = gen.short_name(spec.rsplit("/", 1)[-1][:-3])
            if gen.name_ok(sn):
                cand = sn
                break
        if cand is None and gen.name_ok(gen.short_name(disp)):
            cand = gen.short_name(disp)
        if cand:
            continue  # 機械略称で回収済み（生成器 short_name_recover 側）
        stems = []
        for spec in sorted(pages):
            stem = spec.rsplit("/", 1)[-1][:-3]
            stems.append(re.sub(r"[_\-]\d+$", "", stem))
        rows.append({"subject": gkey, "candidates": sorted(set(stems))[:12]})
    OUT.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print("SHORTEN_QUEUE_DONE rows=%d -> %s" % (len(rows), OUT), flush=True)


if __name__ == "__main__":
    main()
