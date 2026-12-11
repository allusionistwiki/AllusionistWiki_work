#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""post_context.py — ページ本文の引用アンカー（full/<uid>/pK#post-N）から
原文スレッドの前後文脈（±N 投稿）を取り出す共有ユーティリティ。
判定レーン（主題クラスタ・allusion 価値）で YJ_CTX=1 時に使用。"""
import json
import re
from pathlib import Path

W = Path(r"C:\Users\d5dx\Downloads\Code\AllusionistWiki_work")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
L0_RUNS = W / "work" / "yuragi" / "L0" / "runs"
RAW = SITE / "raw" / "bbs"

_UNITS = {}
_POSTS = {}


def _latest():
    return (W / "work" / "yuragi" / "L0" / "latest.txt").read_text(encoding="utf-8").strip()


def jl(fp):
    rows = []
    if not Path(fp).is_file():
        return rows
    with open(fp, encoding="utf-8") as f:
        for i, ln in enumerate(f):
            ln = ln.strip()
            if not ln:
                continue
            try:
                rows.append(json.loads(ln))
            except Exception:
                pass
    return rows


def unit_posts(uid):
    if uid in _POSTS:
        return _POSTS[uid]
    if not _UNITS:
        lat = _latest()
        for u in jl(L0_RUNS / lat / "units.jsonl"):
            src = u.get("source")
            d = (RAW / u["raw_path"].rsplit("/", 1)[0] if src == "jbbs"
                 else RAW / "mixi/373088" / u["title"] if src == "mixi"
                 else RAW / "hatena_flicker")
            _UNITS[u["unit_id"]] = d
    posts = {}
    d = _UNITS.get(uid)
    if d:
        for p in jl(d / "structured.jsonl"):
            n = p.get("post_no")
            body = (p.get("body") or "").strip()
            if n and body:
                posts[int(n)] = body
    _POSTS[uid] = posts
    return posts


ANCHOR_RE = re.compile(r"full/(YJ-[A-Za-z0-9]+)(?:/p\d+)?#post-(\d+)")


def extract_anchors(page_text, limit=4):
    out = []
    seen = set()
    for m in ANCHOR_RE.finditer(page_text):
        key = (m.group(1), int(m.group(2)))
        if key in seen:
            continue
        seen.add(key)
        out.append(key)
        if len(out) >= limit:
            break
    return out


def page_context(page_text, span=10, per_post=110, anchor_per=600, max_anchors=1):
    """アンカー周囲の原文文脈ブロックを返す。
    アンカー先（引用元投稿）は全文に近い形（anchor_per まで）、前後投稿は per_post。"""
    blocks = []
    for uid, n in extract_anchors(page_text, max_anchors):
        posts = unit_posts(uid)
        if not posts:
            continue
        ns = [x for x in range(max(1, n - span), n + span + 1) if x in posts]
        lines = []
        for x in ns:
            if x == n:
                lines.append("▶アンカー先 投稿%d（引用元・全文）: %s" % (
                    x, re.sub(r"\s+", " ", posts[x])[:anchor_per]))
            else:
                lines.append("  投稿%d: %s" % (x, re.sub(r"\s+", " ", posts[x])[:per_post]))
        pk = (n - 1) // 100 + 1
        blocks.append("【原文の流れ %s p%d 投稿%d 前後】\n%s" % (uid, pk, n, "\n".join(lines)))
    return "\n".join(blocks)
