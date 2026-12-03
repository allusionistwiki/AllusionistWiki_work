# -*- coding: utf-8 -*-
"""Lane K5: 高密度上位实体（篇数>=4）の概要精密版を Strata 直列で生成する（品質層・限定 LLM 消費）。

入力 = site entities ページ全文（usage+逐語引用＝既に逐語検証済み・CN 0）。
出力 = work/yuragi/L1/runs/<run>_l1k5/summaries/<slug>.json（term/summary）。
ゲート: 日本語のみ（CN_CHAR 検出時は概要を保存しない）・新規引用を作らない（提示材料のみで書く）。
publish 側が entities ページ冒頭に「## 概要」として決定論付与する。
"""
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_yuragi_allusions as ex
from cn_gate import find_cn

W = Path(ex.__file__).resolve().parent.parent
SITE = Path(r"C:\Users\d5dx\Downloads\Code\YuragiWiki\content\entities")
RUN_ID = time.strftime("%Y%m%dT%H%M", time.localtime()) + "_l1k5"
OUT = W / "work" / "yuragi" / "L1" / "runs" / RUN_ID / "summaries"
OUT.mkdir(parents=True, exist_ok=True)
PROG = W / "data" / (os.environ.get("YJ_K5_PROG") or "yuragi_k5_progress.txt")
MIN_COUNT = int(os.environ.get("YJ_K5_MIN", "4"))

PROMPT = """あなたは同人解析 wiki「ゆらぎの神話」の編集者です。
以下は作中実体「{TERM}」について、原文の逐語引用と出典 ref 付きで使用状況を記録したページです。

このページに **「## 概要」** セクションを追加する文章を書いてください。条件:
1. 提示された材料（使用状況・引用）に書かれている事実だけで構成する。新しい引用・外部知識・推測を足さない。
2. 「この実体は何か」「篇を横断してどう描かれるか（来歴・位置づけの変転）」「表記ゆれや alias があればその関係」を、読み通した读者向けの説明文として 3〜6 段落で書く。
3. 日本語のみ。簡体字・中国語混入禁止。引用文（「」内）を書き込まない（概要は地の文のみ）。
4. 出力は JSON 1 個のみ: {{"summary": "..."}} 他キー不要。

【ページ本文】
{BODY}
"""


def jl(p: Path):
    out = []
    for l in p.read_bytes().decode("utf-8", "replace").splitlines():
        if not l.strip():
            continue
        try:
            r = json.loads(l)
        except Exception:
            continue
        if isinstance(r, dict) and r.get("_meta"):
            continue
        out.append(r)
    return out


def main():
    done = set()
    if PROG.is_file():
        done = {l.strip() for l in PROG.read_text(encoding="utf-8").splitlines() if l.strip()}
    # 既存概要 JSON（旧 run 含む）は再生成対象から恒久除外（LLM 消費の重複防止）
    for _fp in (W / "work" / "yuragi" / "L1" / "runs").glob("*_l1k5/summaries/*.json"):
        done.add(_fp.stem)
    targets = []
    for p in sorted(SITE.glob("*.md")):
        if p.stem == "index":
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"^count: (\d+)$", t[:400], re.M)
        n = int(m.group(1)) if m else 0
        if n >= MIN_COUNT and p.stem not in done:
            targets.append((n, p, t))
    targets.sort(key=lambda x: -x[0])
    ok = err = 0
    for n, p, t in targets:
        tm = re.search(r'title: "([^"]+)"', t)
        term = tm.group(1) if tm else p.stem
        # 概要セクションが既にあればスキップ
        if "## 概要" in t:
            with PROG.open("a", encoding="utf-8") as fd:
                fd.write(p.stem + "\n")
            continue
        body = t
        if len(body) > 14000:
            body = body[:14000]
        raw = None
        for att in range(6):
            try:
                raw = ex.call_llm(PROMPT.replace("{TERM}", term).replace("{BODY}", body),
                                  max_tokens=1400)
                break
            except Exception:
                time.sleep(5 * (2 ** att))
        data = ex.parse_json_lenient(raw) if raw else None
        summary = None
        if isinstance(data, dict):
            s = str(data.get("summary", "")).strip()
            hits, _ = find_cn(s)
            if s and not hits and len(s) >= 120:
                summary = s
        if summary:
            (OUT / f"{p.stem}.json").write_text(
                json.dumps({"term": term, "summary": summary, "count": n}, ensure_ascii=False),
                encoding="utf-8")
            ok += 1
        else:
            err += 1
        with PROG.open("a", encoding="utf-8") as fd:
            fd.write(p.stem + "\n")
        print(f"[laneK5] {p.stem} ok={ok} err={err}", flush=True)
    print(f"[laneK5] FINISH ok={ok} err={err}")


if __name__ == "__main__":
    main()
