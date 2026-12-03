# -*- coding: utf-8 -*-
"""Lane K6: 実世界参照 AE ページ（出現 2 篇以上）の概要精密版を Strata 直列で生成する（品質層・限定 LLM 消費）。

入力 = site allusion_entities ページ全文（使用状況＋逐語引用＝逐語検証済み）。
出力 = work/yuragi/L1/runs/<run>_l1k6/summaries/<slug>.json（term/summary）。
ゲート: 日本語のみ（find_cn 正準で CN 検出時は保存しない）・新規引用を作らない・地の文のみ。
publish 側が allusion_entities ページ冒頭に「## 概要」として決定論付与する。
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
SITE = Path(r"C:\Users\d5dx\Downloads\Code\YuragiWiki\content\allusion_entities")
RUN_ID = time.strftime("%Y%m%dT%H%M", time.localtime()) + "_l1k6"
OUT = W / "work" / "yuragi" / "L1" / "runs" / RUN_ID / "summaries"
OUT.mkdir(parents=True, exist_ok=True)
PROG = W / "data" / (os.environ.get("YJ_K6_PROG") or "yuragi_k6_progress.txt")
MIN_UNITS = int(os.environ.get("YJ_K6_MIN", "2"))

PROMPT = """あなたは同人解析 wiki「ゆらぎの神話」の編集者です。
以下は実世界の対象名「{TERM}」が作中（ファン创作）でどのように使用されているかを、原文の逐語引用と出典 ref 付きで記録したページです。

このページに **「## 概要」** セクションを追加する文章を書いてください。条件:
1. 提示された材料（使用状況・引用）に書かれている事実だけで構成する。新しい引用・外部知識・推測を足さない。
2. 「この対象名が作中で何の文脈で持ち出されるか」「篇ごとに使われ方の違い・変転」「関連する作中実体や作品との関係」を、読み通した読者向けの説明文として 2〜5 段落で書く。
3. 日本語のみ。簡体字・中国語混入禁止。引用文（「」内）を書き込まない（概要は地の文のみ）。
4. 出力は JSON 1 個のみ: {{"summary": "..."}} 他キー不要。

【ページ本文】
{BODY}
"""


def main():
    done = set()
    if PROG.is_file():
        done = {l.strip() for l in PROG.read_text(encoding="utf-8").splitlines() if l.strip()}
    for _fp in (W / "work" / "yuragi" / "L1" / "runs").glob("*_l1k6/summaries/*.json"):
        done.add(_fp.stem)
    targets = []
    for p in sorted(SITE.glob("*.md")):
        if p.stem == "index":
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"(?:篇横断|出現): (\d+) 篇", t[:900])
        n = int(m.group(1)) if m else 1
        if n >= MIN_UNITS and p.stem not in done:
            targets.append((n, p, t))
    targets.sort(key=lambda x: -x[0])
    ok = err = 0
    for n, p, t in targets:
        tm = re.search(r'title: "([^"]+)"', t)
        term = tm.group(1) if tm else p.stem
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
                json.dumps({"term": term, "summary": summary, "units": n}, ensure_ascii=False),
                encoding="utf-8")
            ok += 1
        else:
            err += 1
        with PROG.open("a", encoding="utf-8") as fd:
            fd.write(p.stem + "\n")
        print(f"[laneK6] {p.stem} ok={ok} err={err}", flush=True)
    print(f"[laneK6] FINISH ok={ok} err={err}")


if __name__ == "__main__":
    main()
