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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_yuragi_l1_gen import call_llm
from post_context import page_context

W = Path(r"C:\Users\d5dx\Downloads\Code\AllusionistWiki_work")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
OUT = W / "work" / "yuragi" / "newwiki" / "subject_clusters"
OUT.mkdir(parents=True, exist_ok=True)
BATCH = int(os.environ.get("YJ_BATCH", "12"))
FACES = ["entities", "works", "allusion_entities"]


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


def unit_batches(face, seed_groups):
    pages = sorted((SITE / "content" / face).glob("*.md"))
    by_name = {p.name: p for p in pages}
    batches = []
    used = set()
    # 1) RAG 重複群シードから面内群を batch 単位に（スナップショット後の欠損ページは無視）
    for g in seed_groups:
        names = [n.rsplit("/", 1)[-1] for n in g
                 if n.startswith(face + "/") and n.rsplit("/", 1)[-1] in by_name]
        for i in range(0, len(names), BATCH):
            ch = names[i:i + BATCH]
            if len(ch) >= 2:
                batches.append(ch)
                used.update(ch)
    # 2) 残り
    rest = [p.name for p in pages if p.name not in used]
    for i in range(0, len(rest), BATCH):
        batches.append(rest[i:i + BATCH])
    return batches


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", default="all")
    a = ap.parse_args()
    faces = FACES if a.face == "all" else [a.face]
    # RAG 重複群シード
    try:
        audit = json.loads((W / "work" / "yuragi" / "rag" / "structure_audit.json").read_text(encoding="utf-8"))
        seed_groups = audit["duplicates"]["top_groups"]
    except Exception:
        seed_groups = []
    a0 = load_a0()
    for face in faces:
        fdir = OUT / face
        fdir.mkdir(parents=True, exist_ok=True)
        batches = unit_batches(face, seed_groups)
        print(face, "batches:", len(batches), flush=True)
        for bi, names in enumerate(batches):
            bf = fdir / ("b%04d.json" % bi)
            if bf.is_file():
                continue
            lines = []
            for i, nm in enumerate(names):
                p = SITE / "content" / face / nm
                s = p.read_text(encoding="utf-8", errors="ignore")
                stem = nm[:-3]
                info = "### ページ %d: %s\ntype=%s 本文=%s" % (
                    i + 1, stem, fm_get("type", s[:400]), body_excerpt(s))
                if os.environ.get("YJ_CTX") == "1":
                    try:
                        ctx = page_context(s, span=1, per_post=140, max_anchors=2)
                        if ctx:
                            info += "\n" + ctx
                    except Exception:
                        pass
                if face == "allusion_entities" and nm in a0:
                    r = a0[nm]
                    info += "\nA0判定=%s %s" % (r.get("verdict"), r.get("note", "")[:40])
                lines.append(info)
            prompt = (
                "あなたは『ゆらぎの神話』百科の編集者です。以下のページ群を、同一主題のグループに統合してください。\n"
                "- 同一主題 = 同じ人物・神格・物品・地域・作品・概念を説明しているページ（面違い・名前ゆれ・別表現は同一主題）。\n"
                "- 統合対象外（1 件単独）は自分自身の行にすること。\n"
                "- 主題名は 2〜12 字の日本語（連番・雑多不可）。既存の最も具体的な名前を使う。\n"
                "- 判断に迷うものは無理に統合しない（統合は候補まで・後で全件使用状況を確認する）。\n"
                "出力形式（1グループ1行・他出力不要）:\n主題名|番号,番号,...\n\n対象ページ:\n")
            out = call_with_retry(prompt + "\n".join(lines))
            groups = []
            for ln in out.splitlines():
                if "|" not in ln:
                    continue
                nm, _, nums = ln.partition("|")
                nm = nm.strip().replace(" ", "")
                if not nm or re.search(r"同系\d|^雑多|未分類", nm):
                    continue
                ids = [int(x) for x in re.findall(r"\d+", nums)]
                ids = [i for i in ids if 1 <= i <= len(names)]
                if not ids:
                    continue
                groups.append({"subject": nm, "pages": [names[i - 1] for i in ids]})
            bf.write_text(json.dumps({
                "face": face, "batch": bi, "ts": time.time(),
                "pages": names, "groups": groups}, ensure_ascii=False), encoding="utf-8")
            print("b%04d done groups=%d" % (bi, len(groups)), flush=True)
    print("SUBJECT_CLUSTERS_DONE", flush=True)


if __name__ == "__main__":
    main()
