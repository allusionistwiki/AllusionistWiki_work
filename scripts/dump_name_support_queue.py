#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""dump_name_support_queue.py — 主題名「原文引用サポートなし」群の命名裁定キュー（決定論・非 Strata）。

入力: work/yuragi/newwiki/subject_name_support.json（scan_subject_name_support.py 産出）
照合: build_newwiki_subject_pages.load_groups(0) の gkey→pages から生成器と同じ disp
選択ロジックを再現し、unsupported .site stem に一致する群を特定する。
出力: data/namesupport_queue.jsonl  行: {"subject":<gkey>,"candidates":[面 stem 群],"quotes":N}
スキップ: short_names.jsonl に「引用サポート付き裁定名」が既に記録済み群。
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_newwiki_subject_pages as gen  # noqa: E402

W = HERE.parent
SUP = W / "work" / "yuragi" / "newwiki" / "subject_name_support.json"
OUT = W / "data" / "namesupport_queue.jsonl"
LEDGER = W / "data" / "short_names.jsonl"


def norm(s):
    return unicodedata.normalize("NFKC", re.sub(r"[\s\u3000]+", "", s))


def jl(fp):
    rows = []
    if not fp.is_file():
        return rows
    for ln in fp.read_bytes().decode("utf-8", "replace").splitlines():
        ln = ln.strip()
        if not ln:
            continue
        try:
            rows.append(json.loads(ln))
        except Exception:
            pass
    return rows


def group_quotes_text(pages):
    # 群ページ本文（site 面）から引用全文を集める（support 判定は面本文基準）
    Y = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
    txt = []
    for spec in pages:
        stem = spec.rsplit("/", 1)[-1][:-3]
        p = Y / "content" / "subjects" / (stem + ".md")
        if not p.is_file():
            p = Y / "content" / "old" / "subjects" / (stem + ".md")
        if p.is_file():
            txt.append(p.read_text(encoding="utf-8", errors="replace"))
    return "".join(txt)


def main():
    sup = json.loads(SUP.read_text(encoding="utf-8"))
    ALL = SUP.with_name("subject_name_support_all.jsonl")
    items = []
    if ALL.is_file():
        for ln in ALL.read_bytes().decode("utf-8", "replace").splitlines():
            ln = ln.strip()
            if ln:
                try:
                    items.append(json.loads(ln))
                except Exception:
                    pass
    if not items:
        items = sup["unsupported_sample"]
    unsupported = {u["page"] for u in items}
    print("SCAN unsupported=%d / total=%d" % (len(unsupported), sup["unsupported_total"]))
    groups = gen.load_groups(0)
    done = {}
    for r in jl(LEDGER):
        nm = r.get("name")
        if nm:
            done[r.get("subject")] = nm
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
        # 生成器 short_name 経路（機械略称・LLM 略称）で disp が置換され得る:
        prev = done.get(gkey)
        eff = prev if prev and gen.name_ok(prev) else disp
        if eff not in unsupported:
            continue
        # 裁定名が既に引用サポートを持つなら解決済み → スキップ
        if prev:
            qtxt = norm(group_quotes_text(pages))
            if norm(prev) and norm(prev) in qtxt:
                continue
        cand = []
        for spec in pages:
            st = spec.rsplit("/", 1)[-1][:-3]
            if st not in cand:
                cand.append(st)
        rows.append({"subject": gkey, "candidates": cand[:12],
                     "quotes": len(pages)})
    with OUT.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("QUEUE_WRITTEN", len(rows), OUT.name)


if __name__ == "__main__":
    main()
