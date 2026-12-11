#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""judge_allusion_value.py — A0: allusion_entities 全件の価値判定（new PLAN A0）。
判定: keep / merge(→対象主題) / drop（作成意味なし）。
台帳: work/yuragi/newwiki/allusion_value/ae.jsonl（last-wins・resume 対応）
RAG 証拠（YJ_RAG=1 時）: 各ページに近接原文投稿 top-2 を付与（由来裏付けの確認用）。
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

W = Path(r"C:\Users\d5dx\Downloads\Code\AllusionistWiki_work")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
DATA = W / "work" / "yuragi" / "newwiki" / "allusion_value"
DATA.mkdir(parents=True, exist_ok=True)
BATCH = 10

PROMPT = """あなたは『ゆらぎの神話』百科の編集長です。実世界参照（allusion）ページについて、「それがゆらぎの神話を形作るページとして意味があるか」を判定してください。

価値がある(keep): 作中の主題（人物・神格・物品・地名・概念・作品）と実在の参照元の間に「元にした／借りた／似せて作った」関係があり、その関係が神話の理解や創作構造に効く。例:「作中のXは実在Yに由来する」「意匠源がZである」。
統合(merge): 内容は正しいが単独行になるほどではない。対象主題ページの「由来」に1行で書ける。対象主題名を target に書くこと。
削除(drop): 作る意味がない。語彙が一致するだけ・作中との接線がない・実在側の一般知識で完結している・偶然の数値/型番一致。

ページ本文の引用が実在参照と結ばれる根拠（原文に逐語で現れる名前・意匠・引用）を重視する。掲載場所や形式は根拠にしない。

出力形式（各ページ1行・厳守・他出力不要）:
番号|keep|由来の要点(25字以内)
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


def body_excerpt(s, n=240):
    body = re.sub(r"^---.*?---", "", s, count=1, flags=re.S)
    body = re.sub(r"\s+", " ", body).strip()
    return body[:n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=0)
    a = ap.parse_args()
    ledger = DATA / "ae.jsonl"
    done = set()
    for rec in jl(ledger):
        done.add(rec["page"])
    pages = sorted(p for p in (SITE / "content" / "allusion_entities").glob("*.md") if p.name not in done)
    if a.max:
        pages = pages[:a.max]
    print("target allusion pages:", len(pages), "already:", len(done), flush=True)
    RAGX = None
    if os.environ.get("YJ_RAG") == "1":
        try:
            from yuragi_rag import RagIndex
            RAGX = RagIndex.load()
            print("RAG evidence enabled", flush=True)
        except Exception as e:
            print("RAG disabled:", repr(e)[:80], flush=True)
    n_ok = n_fail = 0
    for bi in range(0, len(pages), BATCH):
        chunk = pages[bi:bi + BATCH]
        blocks = []
        for i, p in enumerate(chunk):
            s = p.read_text(encoding="utf-8", errors="ignore")
            blk = "### ページ %d: %s\n対象: %s\n本文: %s" % (
                i + 1, p.stem, fm_get("title", s[:400]), body_excerpt(s))
            if RAGX is not None:
                try:
                    ev = RAGX.query(p.stem + " " + body_excerpt(s, 150), kind="post", k=2)
                    for h in ev:
                        blk += "\n原文出現: [%0.3f] full/%s :: %s" % (
                            h["sim"], h.get("anchor", h["id"]).replace("full/", ""), h["text"][:80])
                except Exception:
                    pass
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
            verdicts[idx] = {"verdict": v, "note": parts[2] if len(parts) > 2 else ""}
        with ledger.open("a", encoding="utf-8") as fh:
            for i, p in enumerate(chunk):
                v = verdicts.get(i + 1)
                rec = {"page": p.name, "ts": time.time()}
                if v:
                    rec.update(v)
                    n_ok += 1
                else:
                    rec["verdict"] = "judge_fail"
                    n_fail += 1
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print("batch %d/%d done ok=%d fail=%d" % (bi // BATCH + 1,
              (len(pages) + BATCH - 1) // BATCH, n_ok, n_fail), flush=True)
    print("ALLUSION_VALUE_DONE ok=%d fail=%d" % (n_ok, n_fail), flush=True)


if __name__ == "__main__":
    main()
