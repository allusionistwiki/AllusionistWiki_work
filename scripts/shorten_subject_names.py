#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""shorten_subject_names.py — 主題名略称裁定レーン（LLM・Strata 直列）。

入力: data/shorten_queue.jsonl（dump_shorten_queue.py 産出・subject=群 gkey）
文脈: l0_quotes 台帳の引用アンカー → 前後10投稿の原文流れ（post_context・恒久指令）
出力: data/short_names.jsonl（last-wins・resume: 有効名で記録済み gkey はスキップ、
      不採用は未記録 → 再走で自動リトライ）
ゲート: gen.name_ok（2..12字・連番除外・記号のみ除外・CN 除外）。
生成器 build_newwiki_subject_pages.py が同一台帳を disp 選択へ読む。
usage: python scripts/shorten_subject_names.py [--dry]（--dry は LLM 呼出なしの組立確認）
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_newwiki_subject_pages as gen  # noqa: E402
from build_yuragi_l1_gen import call_llm  # noqa: E402
from post_context import page_context  # noqa: E402

W = HERE.parent
QUEUE = W / "data" / "shorten_queue.jsonl"
LEDGER = W / "data" / "short_names.jsonl"
BATCH = int(os.environ.get("YJ_BATCH", "6"))
SPAN = int(os.environ.get("YJ_CTX_SPAN", "10"))
PER_POST = int(os.environ.get("YJ_CTX_PER_POST", "110"))

PROMPT = """あなたは『ゆらぎの神話』百科の編集長です。12 字超の主題名に、表示名（2〜12字）を付けてください。

ルール:
- 最優先は原文の中で実際に使われている短い呼び方（通称・略称・俗称）。下の原文の流れと成員表記から探してください。
- 原文に短い呼び方が無い時は、意味を保った略称を作る（修飾・注記を落とすだけ。語を切り刻まない）。
- 日本語標準字体のみ（簡体字禁止）。「同系N」等の連番・記号のみ・括弧注記は使わない。
- 単体で読める、何の主題か分かる名前。造語の意味が壊れないこと。
- 1主題1行。出力形式（他の出力は不要）:
N|略称名

"""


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


def subject_block(i, r, groups):
    lines = ["【%d】主題名: %s" % (i, r["subject"])]
    cand = [c for c in r.get("candidates", []) if c and c != r["subject"]]
    if cand:
        lines.append("成員表記: " + " ／ ".join(cand[:6]))
    anchors = []
    for spec in sorted(groups.get(r["subject"], []))[:4]:
        p = gen.SITE / "content" / spec
        if not p.is_file():
            continue
        try:
            md = p.read_text(encoding="utf-8")
        except Exception:
            continue
        for q, uid, post in gen.parse_quotes(md)[:1]:
            if uid:
                anchors.append("「%s」 full/%s#post-%d" % (q[:80], uid, int(post)))
        if anchors:
            break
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
        head, _, name = ln.partition("|")
        m = "".join(ch for ch in head if ch.isdigit())
        if not m:
            continue
        idx = int(m)
        if 1 <= idx <= len(chunk):
            out.append((idx, name.strip()))
    return out


def main():
    dry = "--dry" in sys.argv
    queue = jl(QUEUE)
    done = set()
    for r in jl(LEDGER):
        if gen.name_ok(str(r.get("name", "")).strip()):
            done.add(r.get("subject"))
    targets = [r for r in queue if r.get("subject") and r["subject"] not in done]
    lim = int(os.environ.get("YJ_SC_LIMIT", "0"))
    if lim:
        targets = targets[:lim]
    print("shorten targets=%d done=%d batch=%d" % (len(targets), len(done), BATCH), flush=True)
    groups = gen.load_groups(0)
    print("groups loaded=%d" % len(groups), flush=True)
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
            if idx in got:
                rec = {"subject": r["subject"], "name": got[idx], "ts": time.time()}
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                n_ok += 1
            else:
                n_fail += 1
        print("batch %d/%d ok=%d fail=%d" % (
            bi // BATCH + 1, (len(targets) + BATCH - 1) // BATCH, n_ok, n_fail), flush=True)
        time.sleep(1.5)
    f.close()
    print("SHORTEN_NAMES_DONE ok=%d fail=%d" % (n_ok, n_fail), flush=True)


if __name__ == "__main__":
    main()
