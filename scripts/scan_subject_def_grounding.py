#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""scan_subject_def_grounding.py — 主題ページ「## 定義」の原文接地率を決定論で測る。

定義文の 3 字スライディング窓が、そのページ「## 登場の流れ（原文引用）」の逐語引用本文に
出現する割合を grounding ratio として算出（NFKC・空白/記号除去後）。
低 ratio = 定義が引用から検証できない記述を含んでいる候補（fabricate 検出の先行機械ゲート）。
出力: work/yuragi/newwiki/subject_def_grounding.json（page, ratio, miss 例）+ 標準出力に集計。
env: YJ_SCAN_RUN=<run_id>（既定 latest.txt）、YJ_MIN（既定 0.25 未満を FLAG 表示）。
"""
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
SP = W / "work" / "yuragi" / "newwiki" / "subject_pages"
OUT = W / "work" / "yuragi" / "newwiki" / "subject_def_grounding.json"
MIN = float(os.environ.get("YJ_MIN", "0.25"))
DROP_PUNCT = re.compile(r"[\s\u3000、。，．・「」『』《》〈〉（）()【】\[\]{}\-—_:：;；!！?？~〜\u3010\u3011'\"*#/]+")


def norm(s: str) -> str:
    return DROP_PUNCT.sub("", unicodedata.normalize("NFKC", s))


def section(txt: str, header: str):
    m = re.search(r"## " + header + r"[^\n]*\r?\n(.*?)(?=\r?\n## |\Z)", txt, re.S)
    return m.group(1) if m else ""


def main():
    rid = os.environ.get("YJ_SCAN_RUN") or (SP / "latest.txt").read_text(encoding="utf-8").strip()
    rundir = SP / "runs" / rid
    if not rundir.is_dir():
        print("SCAN_RUN_MISSING", rid)
        return 1
    rows = []
    for p in sorted(rundir.glob("*.md")):
        if p.name == "index.md":
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        d = norm(section(txt, "定義"))
        q = norm(re.sub(r"\[YJ-[^\]]*\]\(https?://[^)]*\)", "", section(txt, "登場の流れ")))
        if len(d) < 6:
            rows.append({"page": p.stem, "ratio": 1.0, "deflen": len(d), "miss": []})
            continue
        hits = 0
        miss = []
        total = len(d) - 2
        for i in range(total):
            g = d[i:i + 3]
            if g in q:
                hits += 1
            elif len(miss) < 3:
                miss.append(g)
        rows.append({"page": p.stem, "ratio": round(hits / max(1, total), 3),
                     "deflen": len(d), "miss": miss})
    flagged = [r for r in rows if r["ratio"] < MIN]
    buckets = {"ge0.75": 0, "0.5-0.75": 0, "0.25-0.5": 0, "lt0.25": 0}
    for r in rows:
        x = r["ratio"]
        if x >= 0.75:
            buckets["ge0.75"] += 1
        elif x >= 0.5:
            buckets["0.5-0.75"] += 1
        elif x >= MIN:
            buckets["0.25-0.5"] += 1
        else:
            buckets["lt0.25"] += 1
    out = {"run": rid, "date": time.strftime("%Y-%m-%dT%H:%M"),
           "pages": len(rows), "min_ratio": MIN, "buckets": buckets,
           "flagged": len(flagged), "flag_list": flagged[:400]}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("GROUNDING run=%s pages=%d buckets=%s flagged=%d" % (rid, len(rows), buckets, len(flagged)))
    for r in sorted(flagged, key=lambda x: x["ratio"])[:25]:
        print("  FLAG %.3f %s deflen=%d miss=%s" % (r["ratio"], r["page"], r["deflen"], "/".join(r["miss"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
