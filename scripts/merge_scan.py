#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""merge_scan.py — 表記ゆれ統合候補の機械検出（TAXONOMY.md §1.1 R6 の機械版）。

Entity ページ語を正規化キー（中点/長音/空白/表記のゆれを吸収）で群にし、
2 以上同キーの組を merge_candidate 提案として出す。統合は行わない（提案のみ）。
出力: work/yuragi/L1/runs/<run_id>_l1ms/candidates.jsonl
  {term, key, candidates:[...]}
用法: python scripts/merge_scan.py
"""
import json
import re
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CONTENT = BASE.parent / "YuragiWiki" / "content"
RUNS = BASE / "work" / "yuragi" / "L1" / "runs"


def norm_key(s: str) -> str:
    k = s
    k = k.replace("＝", "").replace("=", "").replace("＝", "")
    k = re.sub(r"[・・・ーｰ\-_\s・・]", "", k)
    # カナ表記のゆれ吸収（長音化・イ音・表記カナの正規化）
    k = k.replace("ゥ", "ウ").replace("ォ", "オ")
    k = k.replace("イェ", "エ").replace("イ", "").replace("ィ", "")
    k = k.replace("エ", "ェ")
    k = k.replace("ディ", "デ").replace("ティ", "テ")
    k = k.replace("ファ", "フィ")
    return k


def main():
    pages = {}
    for p in sorted((CONTENT / "entities").glob("*.md")):
        t = p.read_text(encoding="utf-8", errors="replace")
        m = re.search(r'title:\s*"([^"]*)"', t[:4000])
        term = m.group(1) if m else p.stem
        pages.setdefault(term, p.stem)
    groups = {}
    for term, slug in pages.items():
        groups.setdefault(norm_key(term), []).append(term)
    out = RUNS / f"{time.strftime('%Y%m%dT%H%M')}_l1ms"
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for key, terms in sorted(groups.items()):
        uniq = sorted(set(terms))
        if len(uniq) >= 2 and len(key) >= 3:  # 短キーの偶然衝突を避ける
            for term in uniq:
                rows.append({"term": term, "key": key,
                             "candidates": [t for t in uniq if t != term]})
    (out / "candidates.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    meta = {"run": out.name, "spec": "TAXONOMY.md §1.1 R6 mechanical",
            "pages": len(pages), "rows": len(rows),
            "groups": sum(1 for k, ts in groups.items() if len(set(ts)) >= 2 and len(k) >= 3)}
    (out / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print("RUN", json.dumps(meta, ensure_ascii=False))
    sample = [r for r in rows][:12]
    for r in sample:
        print(" ", r["term"], "->", r["candidates"])


if __name__ == "__main__":
    main()
