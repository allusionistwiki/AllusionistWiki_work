#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""audit_subject_lanes.py — item5 newwiki 主題面 内容監査の実読レーン（ver 汎用・resume 対応）。

入力: work/yuragi/newwiki/subject_sheet_<VER>_<lane>.md（build_subject_audit_sheet.py 産出）
出力: work/yuragi/newwiki/audit_<VER>_read_<lane>.json
  行 = {"id","page","verdict":"ok|major"[,"cause","fix"]}
目的: 定義（地の文）が原文引用・投稿の流れから検証可能か。捏造・外部知識帰属を major にする。
YJ_CTX=1 必須（アンカー先全文＋前後10投稿の原文流れを注入）、YJ_RAG=1（証拠注入）。
Strata 直列 1 本: python scripts/audit_subject_lanes.py --lane 1 [--ver subj1] [--max N]
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_yuragi_l1_gen import call_llm  # noqa: E402
from post_context import page_context  # noqa: E402

SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
OUT = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi/newwiki")
CAUSES = ("fabricate", "external", "quote_mismatch", "meta")
PROMPT_HEAD = (
    "あなたは『ゆらぎの神話』百科 newwiki 主題面の原文準拠監査裁定者です。"
    "対象ページ CURRENT の「定義」節が、添付された原文引用と投稿の流れ（原文証拠）から"
    "検証可能か判定し、JSON 1 行だけを出力してください（説明文不要）。\n"
    '形式: {"id":"001","verdict":"ok"} または {"id":"001","verdict":"major",'
    '"cause":"fabricate|external|quote_mismatch|meta","fix":"20字以内の問題点"}\n'
    "基準（恒久規則）:\n"
    "1. 定義の記述は添付の逐語引用・原文流れ内の事実だけで裏付けられること。"
    "引用にも流れにも現れない固有名・関係・経緯・肩書きを書き足している場合 cause=fabricate。\n"
    "2. 外部知識の持ち込み（作者の他の作品・実在の作品/人物/用語の帰属・一般的な世界観解説の補強）は "
    "cause=external（原文にその接続の明示がないとき）。\n"
    "3. 定義と引用の意味が矛盾している（引用が別の対象・別の話者を述べている）は cause=quote_mismatch。\n"
    "4. 定義が『「ゆらぎの神話」における概念実体』型の定型文＋スレッド列挙のみで実質記述が無い、"
    "または表示・索引メタ記事は cause=meta。\n"
    "5. 引用内で事実が確認でき、補強も矛盾もなければ verdict=ok。原文証拠（検索証拠・原文の流れ）を"
    "根拠とし、推測で判定しない。即決禁止・添付された前後文脈を最後まで読んだ後に裁定。\n対象:\n")


def load_sheet(ver, lane):
    f = OUT / ("subject_sheet_%s_%d.md" % (ver, lane))
    if not f.is_file():
        return []
    txt = f.read_text(encoding="utf-8", errors="ignore")
    blocks = re.split(r"^### ", txt, flags=re.M)[1:]
    items = []
    for b in blocks:
        m = re.match(r"(\d{3})\s+(\S+)", b)
        if not m:
            continue
        items.append({"id": m.group(1), "page": m.group(2), "block": b[:1500]})
    return items


def rag_evidence(text):
    if os.environ.get("YJ_RAG") != "1":
        return ""
    try:
        from yuragi_rag import RagIndex
        idx = rag_evidence.__dict__.setdefault("idx", RagIndex.load())
        ev = idx.query(text[:220], kind="post", k=2)
    except Exception:
        return ""
    out = []
    for h in ev:
        out.append("- 原文出現 [%0.3f] %s :: %s" % (
            h.get("sim", 0), str(h.get("anchor", h.get("id", ""))).replace("full/", ""),
            h.get("text", "")[:120]))
    return "\n".join(out)


def parse_row(txt, rid):
    i = txt.find("{")
    if i < 0:
        return None
    try:
        d, _ = json.JSONDecoder().raw_decode(txt[i:])
    except Exception:
        return None
    if not isinstance(d, dict) or str(d.get("id", "")).zfill(3) != rid:
        return None
    v = str(d.get("verdict", "")).lower()
    if v not in ("ok", "major"):
        return None
    row = {"id": rid, "verdict": v}
    if v == "major":
        cause = str(d.get("cause", "fabricate")).strip()
        if cause not in CAUSES:
            cause = "fabricate"
        row["cause"] = cause
        row["fix"] = str(d.get("fix", "")).strip()[:80]
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lane", type=int, required=True)
    ap.add_argument("--ver", default="subj1")
    ap.add_argument("--max", type=int, default=0)
    a = ap.parse_args()
    items = load_sheet(a.ver, a.lane)
    outp = OUT / ("audit_%s_read_%d.json" % (a.ver, a.lane))
    done = set()
    rows = []
    if outp.is_file():
        try:
            rows = json.loads(outp.read_text(encoding="utf-8"))
            done = {r["id"] for r in rows}
        except Exception:
            rows, done = [], set()
    todo = [it for it in items if it["id"] not in done]
    if a.max:
        todo = todo[:a.max]
    print("lane %d sheet items=%d todo=%d" % (a.lane, len(items), len(todo)), flush=True)
    print("lane %d %s CTX=%s" % (a.lane,
          "RAG=1" if os.environ.get("YJ_RAG") == "1" else "RAG=off",
          "1" if os.environ.get("YJ_CTX") == "1" else "off"), flush=True)
    for i, it in enumerate(todo):
        prompt = PROMPT_HEAD
        stem = it["page"]
        page_txt = ""
        for cand in (SITE / "content" / "subjects" / (stem + ".md"),
                     SITE / "content" / "old" / "subjects" / (stem + ".md")):
            if cand.is_file():
                page_txt = cand.read_text(encoding="utf-8", errors="ignore")
                break
        prompt += "id=%s page=subjects/%s\n" % (it["id"], stem)
        prompt += it["block"][:1400] + "\n"
        if os.environ.get("YJ_CTX") == "1" and page_txt:
            ctx = page_context(page_txt, span=10, per_post=110, anchor_per=600, max_anchors=2)
            if ctx:
                prompt += "\n原文スレッド文脈（アンカー先全文＋前後10投稿）:\n" + ctx + "\n"
        ev = rag_evidence(stem + " " + it["block"][:200])
        if ev:
            prompt += "検索証拠:\n" + ev + "\n"
        row = None
        for attempt in range(4):
            try:
                txt = call_llm(prompt, max_tokens=380)
                row = parse_row(txt, it["id"])
            except Exception as e:
                row = None
                print("ERR", it["id"], repr(e)[:70], flush=True)
            if row:
                break
            time.sleep(5 * (2 ** attempt))
        if row is None:
            row = {"id": it["id"], "verdict": "judge_fail"}
            print("FAIL", it["id"], flush=True)
        row["page"] = "subjects/" + stem
        rows.append(row)
        outp.write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
        if (i + 1) % 10 == 0:
            print("lane %d progress %d/%d" % (a.lane, i + 1, len(todo)), flush=True)
    print("lane %d DONE items=%d rows=%d" % (a.lane, len(items), len(rows)), flush=True)


if __name__ == "__main__":
    main()
