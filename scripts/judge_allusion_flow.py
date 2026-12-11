#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""judge_allusion_flow.py — A1: A0 で merge/drop とした allusion を、
引用投稿の原文スレッド文脈（前後投稿）付きで再判定する（drop 見逃し防止）。
台帳: work/yuragi/newwiki/allusion_value/flow.jsonl（last-wins・resume）
最終値 = final フィールド（keep/merge/drop）。A0 値は保持のみ。
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_yuragi_l1_gen import call_llm
from post_context import page_context

W = Path(r"C:\Users\d5dx\Downloads\Code\AllusionistWiki_work")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
DATA = W / "work" / "yuragi" / "newwiki" / "allusion_value"
BATCH = 6

PROMPT = """あなたは『ゆらぎの神話』百科の編集長です。実世界参照（allusion）ページを、引用が現れた原文スレッドの流れ（前後投稿を含む）を読んで最終判定してください。

keep: 原文の流れの中で、その実在参照が作中の主題を生む材料として実際に機能している（命名・意匠・引用・世界観の素材として使われている）。
merge: 機能はしているが軽い。対象主題ページの由来 1 行になる。target に対象主題名。
drop: 前後の流れを見ても作中の主題生成に接続しない（話題の一貫・比喩の一時的使用・偶然一致）。

出力形式（各ページ1行・厳守・他出力不要）:
番号|keep|機能の要点(25字以内)
番号|merge|対象主題名
番号|drop|理由(15字以内)

"""


def jl(fp):
    rows = []
    if not Path(fp).is_file():
        return rows
    with open(fp, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if ln:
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


def body_excerpt(s, n=200):
    body = re.sub(r"^---.*?---", "", s, count=1, flags=re.S)
    body = re.sub(r"\s+", " ", body).strip()
    return body[:n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=0)
    a = ap.parse_args()
    a0 = {}
    for rec in jl(DATA / "ae.jsonl"):
        a0[rec["page"]] = rec
    ledger = DATA / "flow.jsonl"
    done = set()
    for rec in jl(ledger):
        done.add(rec["page"])
    targets = sorted(nm for nm, r in a0.items()
                     if r.get("verdict") in ("merge", "drop") and nm not in done)
    if a.max:
        targets = targets[:a.max]
    print("A1 targets (merge/drop rejudge):", len(targets), "already:", len(done), flush=True)
    n_ok = n_fail = 0
    for bi in range(0, len(targets), BATCH):
        chunk = targets[bi:bi + BATCH]
        blocks = []
        for i, nm in enumerate(chunk):
            p = SITE / "content" / "allusion_entities" / nm
            if not p.is_file():
                blocks.append("### ページ %d: %s\n(ページ削除済)" % (i + 1, nm[:-3]))
                continue
            s = p.read_text(encoding="utf-8", errors="ignore")
            blk = "### ページ %d: %s\n対象: %s\n本文: %s" % (
                i + 1, nm[:-3], fm_get("title", s[:400]), body_excerpt(s))
            try:
                ctx = page_context(s, span=10, per_post=110, max_anchors=1)
                if ctx:
                    blk += "\n" + ctx
            except Exception:
                pass
            r = a0[nm]
            blk += "\nA0暫定=%s %s" % (r.get("verdict"), r.get("note", "")[:40])
            blocks.append(blk)
        out = call_with_retry(PROMPT + "\n".join(blocks))
        verdicts = {}
        for ln in out.splitlines():
            m = re.match(r"^(\d+)\|", ln.strip())
            if not m:
                continue
            idx = int(m.group(1))
            parts = [x.strip() for x in ln.strip().split("|")]
            if len(parts) < 3:
                continue
            v = parts[1].lower()
            if v not in ("keep", "merge", "drop"):
                continue
            verdicts[idx] = {"final": v, "note": parts[2]}
        with ledger.open("a", encoding="utf-8") as fh:
            for i, nm in enumerate(chunk):
                v = verdicts.get(i + 1)
                rec = {"page": nm, "a0": a0[nm].get("verdict"), "ts": time.time()}
                if v:
                    rec.update(v)
                    n_ok += 1
                else:
                    rec["final"] = "judge_fail"
                    n_fail += 1
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print("batch %d/%d ok=%d fail=%d" % (bi // BATCH + 1,
              (len(targets) + BATCH - 1) // BATCH, n_ok, n_fail), flush=True)
    print("ALLUSION_FLOW_DONE ok=%d fail=%d" % (n_ok, n_fail), flush=True)


if __name__ == "__main__":
    main()
