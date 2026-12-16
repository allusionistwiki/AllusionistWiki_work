#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""adjudicate_subject_name_support.py — 主題名「引用サポート」命名裁定レーン（LLM・Strata 直列）。

背景（subj8 構造因 2026-12-17）: site 主題面 11,784 頁のうち 2,790 群は主題名が
収容引用のどこにも 1 回も出現しない（scan_subject_name_support.py 実測）。
決定論定義は主張を弱めたが（収集した）、群名自体が原文と遊離しているため
LLM に「引用中に実在する呼び方」へ命名し直させる（恒久基準: 組立決定論・LLM は原文読取判定のみ）。

入力: data/namesupport_queue.jsonl（dump_name_support_queue.py 産出・subject=gkey）
出力: data/short_names.jsonl 追記（last-wins・生成器 short_name_llm 経路で disp 置換）
書込ゲート（機械・二重）: gen.name_ok（2..12字・連番/CN/記号のみ除外）
  ＋ 裁定名が収容引用本文（NFKC 正規化）に実在 — サポートなし裁定は書かない
    （未記録 → resume で再判定）。
完了マーカー: === NAMESUPPORT DONE ===
usage: python scripts/adjudicate_subject_name_support.py [--dry]
env: YJ_BATCH=6, YJ_SC_LIMIT=0（>0 で件数制限 probe 用）
"""
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_newwiki_subject_pages as gen  # noqa: E402
from build_yuragi_l1_gen import call_llm  # noqa: E402
from post_context import page_context  # noqa: E402

W = HERE.parent
QUEUE = W / "data" / "namesupport_queue.jsonl"
LEDGER = W / "data" / "short_names.jsonl"
BATCH = int(os.environ.get("YJ_BATCH", "6"))
SPAN = int(os.environ.get("YJ_CTX_SPAN", "10"))
PER_POST = int(os.environ.get("YJ_CTX_PER_POST", "110"))

PROMPT = """あなたは『ゆらぎの神話』百科の編集長です。次の主題群には、群の名前が原文引用の中に一度も現れていません。収容された原文引用だけが正です。引用に実在する呼び方へ主題名を付け直してください。

ルール:
- 命名の根拠は下に提示する原文引用と前後の流れだけ。引用に無い語・外部知識・造語を絶対に使わない。
- 表示名（2〜12字）は引用文章中に実際に出現する表記から選ぶ（そのまま、または括弧注記・修飾を落とすだけ）。
- 引用中に主題を指す語が一切無い群は name を NONE とする（無理に作らない）。
- 日本語標準字体のみ（簡体字禁止）。「同系N」等の連番・記号のみは使わない。
- 1主題1行。出力形式（他の出力は不要）:
N|表示名
（根拠となる引用の語を 1 語だけ添える形も可: N|表示名|根拠語）

"""


def norm(s):
    return unicodedata.normalize("NFKC", re.sub(r"[\s\u3000]+", "", s))


def jl(fp):
    rows = []
    if not Path(fp).is_file():
        return rows
    for ln in fp.read_bytes().decode("utf-8", "replace").splitlines():
        ln = ln.strip()
        if not ln:
            continue
        try:
            r = json.loads(ln)
        except Exception:
            continue
        if isinstance(r, dict) and not r.get("_meta"):
            rows.append(r)
    return rows


def page_quotes_text(subject, groups):
    txt = []
    for spec in sorted(groups.get(subject, [])):
        stem = spec.rsplit("/", 1)[-1][:-3]
        p = gen.SITE / "content" / "subjects" / (stem + ".md")
        if not p.is_file():
            continue
        try:
            txt.append(p.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
    return "".join(txt)


def subject_block(i, r, groups):
    lines = ["【%d】現主題名: %s" % (i, r["subject"])]
    cand = [c for c in r.get("candidates", []) if c]
    if cand:
        lines.append("成員表記: " + " ／ ".join(cand[:6]))
    anchors = []
    quotes = []
    for spec in sorted(groups.get(r["subject"], []))[:2]:
        p = gen.SITE / "content" / spec
        if not p.is_file():
            continue
        try:
            md = p.read_text(encoding="utf-8")
        except Exception:
            continue
        for q, uid, post in gen.parse_quotes(md)[:3]:
            quotes.append("「%s」" % q[:120])
            if uid:
                anchors.append("「%s」 full/%s#post-%d" % (q[:80], uid, int(post)))
        if quotes:
            break
    if quotes:
        lines.append("引用: " + " ".join(quotes[:3]))
    if anchors:
        ctx = page_context("\n".join(anchors), span=SPAN, per_post=PER_POST, max_anchors=1)
        if ctx.strip():
            lines.append(ctx)
    return "\n".join(lines)


def parse_rows(text, chunk):
    out = []
    for ln in text.splitlines():
        ln = ln.strip().strip("+-* ")
        if "|" not in ln:
            continue
        parts = ln.split("|")
        head, name = parts[0], parts[1].strip()
        m = "".join(ch for ch in head if ch.isdigit())
        if not m:
            continue
        idx = int(m)
        if 1 <= idx <= len(chunk):
            out.append((idx, name))
    return out


def main():
    dry = "--dry" in sys.argv
    queue = jl(QUEUE)
    groups = gen.load_groups(0)
    done = set()
    for r in jl(LEDGER):
        nm = str(r.get("name", "")).strip()
        if not nm or nm == "NONE" or not gen.name_ok(nm):
            continue
        qtxt = norm(page_quotes_text(r.get("subject"), groups))
        if qtxt and norm(nm) in qtxt:
            done.add(r.get("subject"))
    targets = [r for r in queue
               if r.get("subject") and r["subject"] not in done]
    lim = int(os.environ.get("YJ_SC_LIMIT", "0"))
    if lim:
        targets = targets[:lim]
    print("namesupport targets=%d done=%d batch=%d" % (len(targets), len(done), BATCH), flush=True)
    n_ok = n_fail = 0
    f = LEDGER.open("a", encoding="utf-8")
    for bi in range(0, len(targets), BATCH):
        chunk = targets[bi:bi + BATCH]
        blocks = [subject_block(i, r, groups) for i, r in enumerate(chunk, 1)]
        prompt = PROMPT + "\n\n".join(blocks)
        if dry:
            print("DRY batch %d/%d prompt_chars=%d" % (
                bi // BATCH + 1, (len(targets) + BATCH - 1) // BATCH, len(prompt)), flush=True)
            continue
        try:
            resp = call_llm(prompt, max_tokens=900)
        except Exception as e:
            print("call_err %s" % e, flush=True)
            resp = ""
        got = {}
        for idx, name in parse_rows(resp, chunk):
            if gen.name_ok(name) and idx not in got:
                got[idx] = name
        for idx, r in enumerate(chunk, 1):
            name = got.get(idx)
            if not name:
                n_fail += 1
                continue
            qtxt = norm(page_quotes_text(r["subject"], groups))
            if not qtxt or norm(name) not in qtxt:
                n_fail += 1  # 書込ゲート: 引用サポートなし裁定は書かない（resume 回収）
                continue
            rec = {"subject": r["subject"], "name": name,
                   "task": "name_support", "ts": time.time()}
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            n_ok += 1
        print("batch %d/%d ok=%d fail=%d" % (
            bi // BATCH + 1, (len(targets) + BATCH - 1) // BATCH, n_ok, n_fail), flush=True)
        time.sleep(2)
    f.close()
    print("=== NAMESUPPORT DONE ok=%d fail=%d ===" % (n_ok, n_fail), flush=True)


if __name__ == "__main__":
    main()
