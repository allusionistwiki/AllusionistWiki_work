#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_subject_defs_deterministic.py — 主題面「## 定義」の決定論組立（追加専用 run）。

背景（台帳 subj5/subj6/subj7 実測）: LLM 定義は regen を重ねても捏造（fabricate）が
91% で収束しない（subj5 73.2% → regen → subj7 91.1%）。ユーザー恒久基準は
「LLM は原文読取・判定・抽出にのみ使い、ページ組立は決定論（台帳逐語引用＋ref）」。
本レーンは定義を地の文の創作にせず、そのページに収容された逐語引用そのものから組む:

  1 行目: 「作中 N 篇・M 件の逐語引用で確認される対象。」
  以降  : 収容引用から長さ順に最大 6 件を逐語のまま箇条列挙（表記は「」＋引用 key）

引用行の逐語性は publish 側で既に検証済み（L0 逐語照合）なので定義の接地は構造上保证。
frontmatter・登場の流れ・他の節はそのまま（定義節のみ書換）。latest.txt は更新しない
（publish 連鎖が供給する run として明示指定して使う）。

env: YJ_DET_RUN=<run_id>（既定 <ts>_l1det）、YJ_DET_DRY=1 で計画のみ。
"""
import json
import os
import re
import shutil
import sys
import time
import unicodedata
from pathlib import Path

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
SP = W / "work" / "yuragi" / "newwiki" / "subject_pages"
DRY = bool(os.environ.get("YJ_DET_DRY"))
MAX_QUOTES = int(os.environ.get("YJ_DET_MAXQ", "6"))

# 行内で nested 「」 を含む引用がある → 各行の「最も深い」閉じBracket まで取る。
# 素の non-greedy（.+?）は最初の 」 で切り、引用文を文中で分断する（実測事故）。
QUOTE_RE = re.compile(r"^>\s*「(.+)」", re.M)
HEAD_RE = re.compile(r"（\s*(\d+)\s*篇[・*]\s*(\d+)\s*引用")


def fm_get(txt, key):
    m = re.search(r'^%s:\s*"?([^"\r\n]+)' % key, txt, re.M)
    return m.group(1).strip() if m else ""


def def_span(txt):
    m = re.search(r"## 定義[^\r\n]*\r?\n(.*?)(?=\r?\n## |\Z)", txt, re.S)
    return (m.start(1), m.end(1)) if m else (None, None)


def flow_head(txt):
    m = re.search(r"## 登場の流れ[^\r\n]*\r?\n(.{0,160})", txt, re.S)
    if not m:
        return None, None
    hh = HEAD_RE.search(m.group(1))
    if not hh:
        return None, None
    return int(hh.group(1)), int(hh.group(2))


def build_def(txt, stem=""):
    body = txt
    n = flow_head(body)
    nposts, nquotes = (n if n else (None, None))
    quotes = QUOTE_RE.findall(body)
    seen = set()
    uniq = []
    for q in quotes:
        # 恒久ゲート（chain v129 三段の①）: BBS/フォーラム由来の素の html コメント
        # マーカー（<!-- / -->）を定義面の引用行から機械除去。未閉じコメントは
        # micromark→esbuild を殺し Quartz CI Full build を全滅させる（CI 49590575052 実測）。
        q = q.replace("<!--", "").replace("-->", "")
        k = unicodedata.normalize("NFKC", re.sub(r"\s+", "", q))
        if k in seen:
            continue
        seen.add(k)
        uniq.append(q.strip())
    # 選別: ① 150 字超は行の反復spam（実測: 「ポニー」連打が定義面を占領）→ 候補から落とす
    #        ② 主題名（stem・title 語）を含む引用を優先 → ③ 短い順
    # 恒久（subj8 構造因 2026-12-17）: 主題名が全文引用に 1 回も出ない群で
    # 「確認される対象」を名乗るのは監査で fabricate 判定（実測 2,790 群・30.1%）。
    #   ・サポート済み → 定義面に名前を含む引用のみを列挙する（非支持引用を混ぜない）
    #   ・未サポート → ヘッダを収集事実のみに弱める（確認主張をしない）
    def _n(s):
        return unicodedata.normalize("NFKC", re.sub(r"[\s\u3000]+", "", s))
    core = re.sub(r"[『』【】\[\]（）()]", "", stem).replace("_", "")
    core_n = _n(core)
    supported = bool(core_n) and any(core_n in _n(q) for q in uniq)
    cand = [q for q in uniq if len(q) <= 150] or uniq
    if supported:
        cand = [q for q in cand if core_n in _n(q)] or cand
    def rank(q):
        return (0 if (core and core in q) else 1, len(q), q)
    sel = sorted(cand, key=rank)[:MAX_QUOTES]
    lines = []
    verb = "確認される" if supported else "収集した"
    if nposts and nquotes:
        lines.append("作中 %d 篇・%d 件の逐語引用で%s対象。" % (nposts, nquotes, verb))
    else:
        lines.append("作中の逐語引用で%s対象。" % verb)
    total = 0
    for q in sel:
        if total + len(q) > 1100:
            continue
        lines.append("- 「%s」" % q.replace("<!--", "").replace("-->", ""))  # 恒久ゲート①: html マーカー機械除去
        total += len(q)
    return "\n".join(lines)


def main():
    latest = (SP / "latest.txt").read_text(encoding="utf-8").strip()
    src = SP / "runs" / latest
    if not src.is_dir():
        print("DET_SRC_MISSING", src)
        return 1
    ts = time.strftime("%Y%m%dT%H%M")
    rid = os.environ.get("YJ_DET_RUN") or (ts + "_l1det")
    dst = SP / "runs" / rid
    if DRY:
        print("DET_DRY src=%s out=%s" % (latest, rid))
    pages = [p for p in src.glob("*.md") if p.name != "index.md"]
    n_def = 0
    n_empty = 0
    for p in pages:
        txt = p.read_text(encoding="utf-8", newline="")
        s, e = def_span(txt)
        if s is None:
            n_empty += 1
            continue
        new = build_def(txt, stem=p.stem)
        nl = "\r\n" if "\r\n" in txt[s:e] else "\n"
        out = txt[:s] + new + nl + txt[e:]
        # 恒久ゲート（②）: 定義節以外の節（登場の流れ等）に BBS 由来の素の
        # コメントマーカーが混ざることがある。未閉じ（open/close 不均衡）なら
        # 全マーカー除去 — 主題面は逐語層ではないので原文保全の対象外。
        if out.count("<!--") != out.count("-->"):
            out = out.replace("<!--", "").replace("-->", "")
        if not DRY:
            dst.mkdir(parents=True, exist_ok=True)
            (dst / p.name).write_text(out, encoding="utf-8", newline="")
        n_def += 1
    if not DRY:
        idx = src / "index.md"
        if idx.is_file():
            shutil.copy2(idx, dst / "index.md")
        meta = {
            "run_id": rid,
            "derived_from": latest,
            "tool": "build_subject_defs_deterministic.py",
            "date": time.strftime("%Y-%m-%dT%H:%M"),
            "params": {"max_quotes": MAX_QUOTES},
            "reason": "subj7 監査で LLM 定義 major 91.1%（fabricate 90）→ 定義層の決定論組立へ切替（恒久基準: ページ組立は決定論）",
            "pages": n_def,
            "no_def_section": n_empty,
        }
        (dst / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print("DET_DONE run=%s pages=%d no_def=%d dry=%d" % (rid, n_def, n_empty, int(DRY)), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
