#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""cluster_newwiki_subjects.py — 段階A: 主題クラスタ台帳（new PLAN）。
3 面（entities/works/allusion_entities）のページを 24 件/batch で LLM 全件実読し、
「同一主題」の統合候補群を作る（面間統合含む）。統合は候補提示まで（確定は全話使用状況確認）。
台帳: work/yuragi/newwiki/subject_clusters/<face>/b<idx>.json（resume 対応）
入力: 現行 frontmatter（title/type/system 葉）+ RAG 類似グループシード + allusion 価値判定（A0 台帳）。
"""
import argparse
import json
import os
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from build_yuragi_l1_gen import call_llm
from post_context import page_context

W = Path(r"C:\Users\d5dx\Downloads\Code\AllusionistWiki_work")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
OUT = W / "work" / "yuragi" / "newwiki" / "subject_clusters"
OUT.mkdir(parents=True, exist_ok=True)
BATCH = int(os.environ.get("YJ_BATCH", "6"))
FACES = ["entities", "works", "allusion_entities"]

PROMPT = """あなたは『ゆらぎの神話』百科の編集長です。新旧 3 面（entities/works/allusion_entities）のページ群を全文読み、同一主題の統合候補グループを作ってください。new 版では同じ主題は 1 ページ（dossier）に統合されます。

ルール:
- 同一対象（同一人物/同一作品/同一事項/同一概念）を扱うページは 1 グループ。面が違っても同一主題なら統合（works+entities+allusion を 1 主題へ）。名前ゆれ・別表現も同一対象なら統合。
- 単なる関連・登場・対立は別グループ。名前類似だけでは統合しない。
- 独立主題は自分の番号のみのグループとすること。
- 原文の流れ（引用投稿の前後投稿）に根拠がある結合を優先する。
- 判断に迷うものは無理に統合しない（候補まで。確定は全話使用状況確認）。
- ページ番号のみを使う。ページ名は書き写さない。他出力不要。

出力形式（1グループ1行）:
1: 番号,番号,...
2: 番号

"""


def jl(fp):
    rows = []
    if not Path(fp).is_file():
        return rows
    with open(fp, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                rows.append(json.loads(ln))
            except Exception:
                pass
    return rows


def call_with_retry(prompt, tries=5):
    for i in range(tries):
        try:
            out = call_llm(prompt)
            if out and out.strip():
                return out
        except Exception as e:
            print("  llm retry", i, repr(e)[:90], flush=True)
        time.sleep(5 * (2 ** i))
    return ""


def fm_get(k, s):
    m = re.search(r'^%s: "?([^"\n]+)' % k, s, re.M)
    return m.group(1).strip() if m else ""


def body_excerpt(s, n=120):
    body = re.sub(r"^---.*?---", "", s, count=1, flags=re.S)
    body = re.sub(r"\s+", " ", body).strip()
    return body[:n]


def load_a0():
    v = {}
    for rec in jl(W / "work" / "yuragi" / "newwiki" / "allusion_value" / "ae.jsonl"):
        v[rec["page"]] = rec  # last-wins
    return v


def all_pages():
    out = []
    for face in FACES:
        for p in sorted((SITE / "content" / face).glob("*.md")):
            out.append("%s/%s" % (face, p.name))
    return out


_VM = None


def vecmap():
    global _VM
    if _VM is None:
        from yuragi_rag import RagIndex
        ri = RagIndex.load()
        mat = ri.vecs / (np.linalg.norm(ri.vecs, axis=1, keepdims=True) + 1e-9)
        _VM = {}
        for i, pid in enumerate(ri.ids):
            r = ri.rows.get(pid)
            meta = r.get("meta", {}) if r else {}
            rel = meta.get("rel")
            if rel and rel not in _VM:
                _VM[rel] = mat[i]
    return _VM


def subdivide(members, cap=30, thresh=0.85):
    """大型連結成分を埋め込み貪欲クラスタで cap 以下の小主題に細分。"""
    vm = vecmap()
    pool = [m for m in members if m in vm]
    missing = [m for m in members if m not in vm]
    groups = []
    while pool:
        seed = pool[0]
        rest = pool[1:]
        if not rest:
            groups.append([seed])
            pool = []
            break
        sims = np.stack([vm[x] for x in rest]) @ vm[seed]
        order = np.argsort(-sims)
        picks, keep = [], []
        for j in order:
            if sims[j] >= thresh and len(picks) < cap - 1:
                picks.append(rest[j])
            else:
                keep.append(rest[j])
        groups.append(sorted([seed] + picks))
        pool = keep
    for i in range(0, len(missing), cap):
        groups.append(missing[i:i + cap])
    return groups


def seed_batches(audit_fp):
    """RAG 構造監査の同一主題群（same_face top_groups + cross_face 全件ペア台帳）を
    連結成分化し、大型成分は埋め込み細分して batch 分割する。"""
    au = json.load(open(audit_fp, encoding="utf-8"))
    par = {}

    def find(x):
        while par.setdefault(x, x) != x:
            par[x] = par[par[x]]
            x = par[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            par[ra] = rb

    for grp in au.get("duplicates", {}).get("top_groups", []):
        for x in grp[1:]:
            union(grp[0], x)
    for key in ("works_entities_sample", "entities_allusion_sample"):
        for pr in au.get("cross_face", {}).get(key, []):
            union(pr[0], pr[1])
    cp = W / "work" / "yuragi" / "rag" / "cross_pairs.jsonl"
    if cp.is_file():
        for rec in jl(cp):
            if rec.get("sim", 0) >= 0.88:
                union(rec["a"], rec["b"])
    comps = {}
    for node in list(par):
        comps.setdefault(find(node), []).append(node)
    batches = []
    for members in sorted(comps.values()):
        members = sorted(members)
        groups = [members] if len(members) <= 40 else subdivide(members)
        for grp in groups:
            grp = sorted(grp)
            for i in range(0, len(grp), BATCH):
                ch = grp[i:i + BATCH]
                if len(ch) >= 2:
                    batches.append(ch)
    return batches


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=0)
    a = ap.parse_args()
    pages = all_pages()
    by_rel = {p: SITE / "content" / p for p in pages}
    a0 = load_a0()
    batches = seed_batches(W / "work" / "yuragi" / "rag" / "structure_audit.json")
    used = set()
    for b in batches:
        used.update(b)
    rest = [p for p in pages if p not in used]
    for i in range(0, len(rest), BATCH):
        batches.append(rest[i:i + BATCH])
    ledger = OUT / "subjects.jsonl"
    done = {rec["batch"] for rec in jl(ledger) if "batch" in rec}
    if a.max:
        batches = batches[:a.max]
    print("PAGES:", len(pages), "BATCHES:", len(batches), "done:", len(done), flush=True)
    n_ok = n_fail = 0
    for bi, chunk in enumerate(batches):
        if bi in done:
            continue
        lines = []
        for i, rel in enumerate(chunk):
            try:
                s = by_rel[rel].read_text(encoding="utf-8", errors="ignore")
            except Exception:
                lines.append("### ページ %d: %s\n(欠損)" % (i + 1, rel))
                continue
            info = "### ページ %d: %s\ntype=%s 本文=%s" % (
                i + 1, rel, fm_get("type", s[:400]), body_excerpt(s))
            if os.environ.get("YJ_CTX") == "1":
                try:
                    ctx = page_context(s, span=10, per_post=110, max_anchors=1)
                    if ctx:
                        info += "\n" + ctx
                except Exception:
                    pass
            if rel.startswith("allusion_entities/"):
                nm = rel.split("/", 1)[1]
                if nm in a0:
                    r = a0[nm]
                    info += "\nA0判定=%s %s" % (r.get("verdict"), r.get("note", "")[:40])
            lines.append(info)
        out = call_with_retry(PROMPT + "\n".join(lines))
        groups = []
        for ln in out.splitlines():
            m = re.match(r"^\s*\d+\s*[:：]\s*(.*)$", ln)
            if not m:
                continue
            nums = [int(x) for x in re.findall(r"\d+", m.group(1))]
            members = sorted({chunk[x - 1] for x in nums if 1 <= x <= len(chunk)})
            if members:
                groups.append(members)
        rec = {"batch": bi, "pages": chunk, "groups": groups, "ts": time.time()}
        if groups:
            n_ok += 1
        else:
            rec["status"] = "no_groups"
            n_fail += 1
        with ledger.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print("batch %d/%d ok=%d nos=%d" % (bi + 1, len(batches), n_ok, n_fail), flush=True)
    print("SUBJECT_CLUSTERS_DONE ok=%d nos=%d" % (n_ok, n_fail), flush=True)


if __name__ == "__main__":
    main()
