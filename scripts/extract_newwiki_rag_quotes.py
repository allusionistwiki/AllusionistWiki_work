#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""extract_newwiki_rag_quotes.py — 段階B gap 回収レーンその2（決定論・非 Strata・並列可）。

対象: extract_newwiki_l0_quotes.py（総称逐語検索）でも引用が採れなかった no_quotes 群。
做法: 主題面ページの定義文＋総称を RAG 埋め込み検索（kind=post）にかけ、
     近い原文断片（top-k）を逐語ゲート（norm(body) 連続部分文字列）で検証して採る。
出力: work/yuragi/newwiki/subject_pages/l0_quotes.jsonl へ追記（台帳は同一・生成器は union で読む）。
env: YJ_RQ_LIMIT=対象上限 / YJ_RQ_SIM=最小 sim(既定 .55) / YJ_RQ_K=top-k(既定 12)
     YJ_RQ_CAP=1群あたり引用上限(既定 4) / YJ_RQ_UNITS_CAP=1群あたり篇上限(既定 10)
"""
import json
import os
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_newwiki_subject_pages as gen  # noqa: E402
from extract_newwiki_l0_quotes import term_surfaces  # noqa: E402
from cn_gate import find_cn  # noqa: E402

OUT = gen.OUTROOT / "l0_quotes.jsonl"
norm = gen.norm


def jl(fp):
    rows = []
    if not Path(fp).is_file():
        return rows
    for ln in Path(fp).read_bytes().decode("utf-8", "replace").splitlines():
        ln = ln.strip()
        if not ln:
            continue
        try:
            rows.append(json.loads(ln))
        except Exception:
            pass
    return rows


def body_map_for_uid(by_id, cache, uid):
    """uid の (post_no -> norm(body), 原文body) 対応（キャッシュ付き・必要 uid のみ読む）。"""
    if uid in cache:
        return cache[uid]
    u = by_id.get(uid) or {}
    src = u.get("source", "")
    rp = u.get("raw_path") or ""
    if src == "jbbs":
        d = gen.SITE / "raw" / "bbs" / rp.rsplit("/", 1)[0]
    elif src == "mixi":
        d = gen.SITE / "raw" / "bbs" / "mixi/373088" / u.get("title", "")
    else:
        d = gen.SITE / "raw" / "bbs" / "hatena_flicker"
    m = {}
    for r in gen.jl(d / "structured.jsonl"):
        body = r.get("body") or ""
        post = r.get("post_no")
        if not body or not post:
            continue
        m[int(post)] = (norm(body), body)
    cache[uid] = m
    return m


def page_definition(pages):
    """面ページ本文の定義節テキスト（検索クエリ材料・frontmatter とリンク除去）。"""
    for spec in sorted(pages):
        face, _, fn = spec.partition("/")
        if face not in gen.FACES:
            continue
        if not fn.endswith(".md"):
            fn += ".md"
        p = gen.SITE / "content" / face / fn
        if not p.is_file():
            continue
        raw = p.read_text(encoding="utf-8", errors="ignore")
        body = re.sub(r"^---.*?---", "", raw, count=1, flags=re.S)
        body = re.sub(r"\[\[[^\]]+\]\]", " ", body)
        body = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", body)
        body = re.sub(r"[#>*`\-]+", " ", body)
        body = re.sub(r"\s+", " ", body).strip()
        if len(body) > 60:
            return body[:400]
    return ""


def main():
    t0 = time.time()
    limit = int(os.environ.get("YJ_RQ_LIMIT", "0"))
    min_sim = float(os.environ.get("YJ_RQ_SIM", "0.55"))
    k = int(os.environ.get("YJ_RQ_K", "12"))
    qcap = int(os.environ.get("YJ_RQ_CAP", "4"))
    ucap = int(os.environ.get("YJ_RQ_UNITS_CAP", "10"))

    groups = gen.load_groups(0)
    print("groups=%d" % len(groups), flush=True)

    # 既存台帳（l0 逐語レーン）で既に引用を持つ群は対象外
    have = set()
    for r in jl(OUT):
        if r.get("subject") and r.get("quote"):
            have.add(r["subject"])

    # no_quotes 群（生成器と同一ゲートで引用収数 0 を再現）＋ l0 レーン未回収
    targets = []
    for gkey, pages in sorted(groups.items()):
        disp = None
        for spec in pages:
            stem = spec.rsplit("/", 1)[-1][:-3]
            if gen.name_ok(stem):
                disp = stem
                break
        if disp is None:
            disp = sorted(pages, key=len)[0].rsplit("/", 1)[-1][:-3]
        if not gen.name_ok(disp):
            continue
        disp = re.sub(r"[_\-]\d+$", "", disp)
        nq = 0
        for spec in sorted(pages):
            face, _, fn = spec.partition("/")
            if face not in gen.FACES:
                continue
            if not fn.endswith(".md"):
                fn += ".md"
            p = gen.SITE / "content" / face / fn
            if not p.is_file():
                continue
            for q, uid, post in gen.parse_quotes(p.read_text(encoding="utf-8", errors="ignore")):
                if uid is None:
                    continue
                if norm(q) in gen.unit_text(gen.canon_unit(uid) or uid):
                    nq += 1
        if nq == 0 and gkey not in have:
            targets.append((gkey, disp, pages))
    if limit:
        targets = targets[:limit]
    print("rag targets=%d" % len(targets), flush=True)
    if not targets:
        print("RAG_QUOTES_DONE hit=0", flush=True)
        return

    from yuragi_rag import RagIndex  # noqa: E402
    ix = RagIndex.load()
    by_id, _, _ = gen.unit_index()
    body_cache = {}

    new_rows = []
    hit_subjects = 0
    n = 0
    for gkey, disp, pages in targets:
        n += 1
        surfaces = sorted(term_surfaces(disp, pages))[:8]
        definition = page_definition(pages)
        qtext = disp + " " + " ".join(surfaces[:5]) + " " + definition[:350]
        try:
            hits = ix.query(qtext, kind="post", k=k, min_sim=min_sim)
        except Exception as e:
            print("  query err", gkey[:40], repr(e)[:80], flush=True)
            hits = []
        taken = 0
        units_used = set()
        for h in hits:
            if taken >= qcap:
                break
            uid = h.get("uid")
            post = int(h.get("n") or 0)
            text = h.get("text") or ""
            if not uid or not post:
                continue
            if len(text) < 12:
                continue
            bm = body_map_for_uid(by_id, body_cache, uid)
            ent = bm.get(post)
            if not ent:
                continue
            if norm(text) not in ent[0]:
                continue  # 逐語ゲート（corpus 断片が原文実体のときのみ採用）
            if len(units_used) >= ucap:
                break
            units_used.add(uid)
            taken += 1
            new_rows.append({"subject": gkey, "disp": disp, "uid": uid,
                             "post": post, "quote": text.strip(),
                             "via": "rag", "sim": h.get("sim")})
        if taken:
            hit_subjects += 1
        if n % 50 == 0:
            print("progress %d/%d hit_subjects=%d quotes=%d" % (n, len(targets), hit_subjects, len(new_rows)), flush=True)

    if new_rows:
        with open(OUT, "a", encoding="utf-8") as f:
            for r in new_rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("elapsed=%.0fs" % (time.time() - t0), flush=True)
    print("RAG_QUOTES_DONE hit_subjects=%d quotes=%d targets=%d" % (hit_subjects, len(new_rows), len(targets)), flush=True)


if __name__ == "__main__":
    main()
