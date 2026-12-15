#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""build_subject_audit_sheet.py — item5 newwiki 主題面 内容監査シートの層化生成。

YuragiWiki content/subjects/*.md から quotes 件数バケツ層化で N 件抽出し、
LANES 枚（N/LANES 件）へ分割して work/yuragi/newwiki/subject_sheet_<VER>_<lane>.md へ出す。
監査目的 = 「定義（地の文）が原文引用・流れから検証可能か（捏造・外部知識ゼロ）」。
env: YJ_AUDIT_VER（既定 subj1）、YJ_SEED（既定 20271214）、YJ_N（既定 500）、YJ_LANES（既定 5）。
id はゼロ埋め 3 桁（001..）— プロンプト形式例と逐語一致させる（監査シート id 教訓）。
"""
import os
import random
import re
from pathlib import Path

SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
OUT = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi/newwiki")
VER = os.environ.get("YJ_AUDIT_VER", "subj1")
SEED = int(os.environ.get("YJ_SEED", "20271214"))
N = int(os.environ.get("YJ_N", "500"))
LANES = int(os.environ.get("YJ_LANES", "5"))


def fm_get(txt, key):
    m = re.search(r"^%s:\s*\"?([^\"\r\n]+)" % key, txt, re.M)
    return m.group(1).strip() if m else ""


def main():
    pages = []
    for p in (SITE / "content" / "subjects").glob("*.md"):
        if p.name == "index.md":
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        try:
            qn = int(fm_get(txt, "quotes") or 0)
        except ValueError:
            qn = 0
        world = fm_get(txt, "world")
        dm = re.search(r"## 定義\r?\n(.*?)(?=\r?\n## )", txt, re.S)
        dfn = dm.group(1).strip() if dm else ""
        quotes = re.findall(r"^> (.+)$", txt, re.M)
        pages.append((p.stem, qn, world, dfn, quotes))

    def bucket(q):
        if q <= 1:
            return 0
        if q <= 4:
            return 1
        if q <= 9:
            return 2
        return 3

    random.seed(SEED)
    by = {b: [] for b in range(4)}
    for it in pages:
        by[bucket(it[1])].append(it)
    picked, picked_keys = [], set()
    total = len(pages)
    # 対象指定モード（再生成検証など）: YJ_LIST=<slug 一覧（subjects/<slug> 行）>
    LISTF = os.environ.get("YJ_LIST", "")
    if LISTF:
        want = set()
        for ln in Path(LISTF).read_text(encoding="utf-8").splitlines():
            s = ln.strip().split("/")[-1]
            if s:
                want.add(s)
        picked = [it for it in pages if it[0] in want]
        missing = len(want) - len(set(it[0] for it in picked))
        picked.sort(key=lambda x: x[0])
        per = (len(picked) + LANES - 1) // LANES
        OUT.mkdir(parents=True, exist_ok=True)
        counts = []
        for li in range(LANES):
            chunk = picked[li * per:(li + 1) * per]
            if not chunk:
                continue
            lines = ["# subject audit sheet %s lane %d (targeted)\n\n" % (VER, li + 1)]
            for i, (stem, q, world, dfn, quotes) in enumerate(chunk):
                lines.append("### %03d %s\nworld=%s quotes=%d\n" % (i + 1, stem, world, q))
                lines.append("## 定義\n%s\n" % dfn[:600])
                lines.append("### 引用\n")
                for qq in quotes[:4]:
                    lines.append("> %s\n" % qq[:220])
                lines.append("\n")
            (OUT / ("subject_sheet_%s_%d.md" % (VER, li + 1))).write_text(
                "".join(lines), encoding="utf-8")
            counts.append(len(chunk))
        print("SHEET_TARGET ver=%s picked=%d missing=%d lanes=%s" % (VER, len(picked), missing, counts), flush=True)
        return
    for b in range(4):
        lst = by[b]
        if not lst:
            continue
        k = max(1, round(N * len(lst) / total))
        for it in random.sample(lst, min(k, len(lst))):
            picked.append(it)
            picked_keys.add(it[0])
    pool = [it for lst in by.values() for it in lst if it[0] not in picked_keys]
    while len(picked) < N and pool:
        it = pool.pop(random.randrange(len(pool)))
        picked.append(it)
    picked = picked[:N]
    picked.sort(key=lambda x: x[0])
    per = (len(picked) + LANES - 1) // LANES
    OUT.mkdir(parents=True, exist_ok=True)
    counts = []
    for li in range(LANES):
        chunk = picked[li * per:(li + 1) * per]
        if not chunk:
            continue
        lines = ["# subject audit sheet %s lane %d (seed %d)\n\n" % (VER, li + 1, SEED)]
        for i, (stem, q, world, dfn, quotes) in enumerate(chunk):
            lines.append("### %03d %s\nworld=%s quotes=%d\n" % (i + 1, stem, world, q))
            lines.append("## 定義\n%s\n" % dfn[:600])
            lines.append("### 引用\n")
            for qq in quotes[:4]:
                lines.append("> %s\n" % qq[:220])
            lines.append("\n")
        (OUT / ("subject_sheet_%s_%d.md" % (VER, li + 1))).write_text(
            "".join(lines), encoding="utf-8")
        counts.append(len(chunk))
    print("SHEET_DONE total=%d lanes=%d per=%s seed=%d ver=%s" % (
        len(picked), len(counts), counts, SEED, VER))


if __name__ == "__main__":
    main()
