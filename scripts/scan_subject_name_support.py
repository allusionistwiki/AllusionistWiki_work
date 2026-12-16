#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scan_subject_name_support.py — 主題面の group 名サポート機械スキャン（監査専用、site 非編集）。

判定: ページ収容の逐語引用（`> 「...」` 全文・greedy）に主題名 core が
1 回も現れないページ = name-unsupported（fabricate 判定の構造因）。
併せて定義ヘッダ「作中 N 篇・M 件」と実引用行数の機械照合を出す。
出力: work/yuragi/newwiki/subject_name_support.json（集計 + unsupported stem list）。
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

Y = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
FACE = Y / "content" / "subjects"
OUT = W / "work" / "yuragi" / "newwiki" / "subject_name_support.json"

QUOTE_RE = re.compile(r"^>\s*「(.+)」", re.M)
DEF_RE = re.compile(r"^## 定義[^\r\n]*\r?\n(.*?)(?=\r?\n## |\Z)", re.S | re.M)
HEAD_RE = re.compile(r"作中 (\d+) 篇・(\d+) 件の逐語引用")


def norm(s):
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"[\s\u3000]+", "", s)
    return s


def core_of(stem):
    c = re.sub(r"[『』【】\[\]（）()]", "", stem)
    c = re.sub(r"_.+$", "", c)  # 英字スラッグの接尾（HF_フッ化水素 -> HF）は全名を使う
    return c


def main():
    pages = [p for p in FACE.glob("*.md") if p.name != "index.md"]
    total = 0
    unsupported = []
    head_mismatch = []
    no_def = 0
    for p in pages:
        total += 1
        txt = p.read_text(encoding="utf-8", errors="replace")
        stem = p.stem
        quotes = QUOTE_RE.findall(txt)
        qtxt = norm("".join(quotes))
        core = core_of(stem)
        core_n = norm(core)
        m = DEF_RE.search(txt)
        if m is None:
            no_def += 1
        supported = bool(core_n) and (core_n in qtxt)
        # 部分的サポート: 主題名の主要 3 字以上部分が引用に存在
        partial = False
        if not supported and len(core_n) >= 3:
            for L in range(len(core_n) - 1, 2, -1):
                if core_n[:L] in qtxt:
                    partial = True
                    break
        if not supported:
            unsupported.append({"page": stem, "partial": partial,
                                "nq": len(quotes)})
        if m:
            head = HEAD_RE.search(m.group(1))
            if head:
                nposts, nq = int(head.group(1)), int(head.group(2))
                # 本文全体の引用行（flow 含む）との整合: M 件が実引用行数の 2 倍超なら計数乖離
                if nq > 2 * max(len(quotes), 1) + 5:
                    head_mismatch.append({"page": stem, "head_m": nq,
                                           "lines": len(quotes)})
    res = {
        "date": sys.argv[1] if len(sys.argv) > 1 else "",
        "pages": total,
        "no_def": no_def,
        "unsupported_total": len(unsupported),
        "unsupported_full": sum(1 for u in unsupported if not u["partial"]),
        "unsupported_partial": sum(1 for u in unsupported if u["partial"]),
        "head_count_mismatch": len(head_mismatch),
        "unsupported_sample": unsupported[:40],
        "head_mismatch_sample": head_mismatch[:40],
    }
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    # 全件台帳（裁定レーン入力は sample ではなく全件）
    ALL = OUT.with_name("subject_name_support_all.jsonl")
    with ALL.open("w", encoding="utf-8") as f:
        for u in unsupported:
            f.write(json.dumps(u, ensure_ascii=False) + "\n")
    print("NAME_SUPPORT pages=%d unsupported=%d (full=%d partial=%d) head_mismatch=%d no_def=%d"
          % (total, len(unsupported), res["unsupported_full"],
             res["unsupported_partial"], len(head_mismatch), no_def))


if __name__ == "__main__":
    main()
