# -*- coding: utf-8 -*-
"""Lane M3: P4 収録創作（judged_p4 creative 1,270 件）の作中侧抽出（M v2 厳格基準・post 単位）。

P4 で新規収録した作品ページに対応する原文 post へ作中实体抽出を流し、
Q（gen_yuragi_intra_pages.py）の第三台帳として实体面へ合流させる。
出力: work/yuragi/L1/runs/20261123T1200_l1intra3/extract/<uid>_<post>.jsonl
progress: data/yuragi_intra3_progress.txt（uid:post 済行）
Strata 直列 workers=1（他 LLM ジョブ non-running 時に起動）。
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_yuragi_allusions as ex

W = Path(ex.__file__).resolve().parent.parent
JUDGE = W / "data" / "yuragi_works_judged_p4.jsonl"
OUT = W / "work" / "yuragi" / "L1" / "runs" / "20261123T1200_l1intra3"
PROG = W / "data" / "yuragi_intra3_progress.txt"

PROMPT = """あなたは『ゆらぎの神話』の**作中創作实体**抽出者です（実世界参照の抽出は別レーンで済んでいます。ここでは作中側のみの抽出）。
対象: 参加者の創作活動によって作中世界に存在するもの — 登場人物・作中国家/組織・制度・魔法体系や技術用語（精霊魔術・言語魔術・因縁呪術・順正化処理 型）・武器/道具・作中地名・作中戦争/事件・作中の創作物（架空ゲーム/書籍）・思想/概念（万民友和 型）・作中ブランド商品。
規則:
- 一般名詞単体（精霊・武器・魔力・国家 など、修飾のない語）は抽出しない。**複合語・固有化された語**のみ。
- 実世界対象への参照（実在神話・作品・人物名）は抽出しない。
- 創作活動がない単純言及は抽出しない（一度触れる小道具・会話の一語）。
出力 JSON のみ:
{"items":[{"term":"作中名義/概念名","usage":"使用状況 1〜2 文（日本語・原文の事実）","quotes":[{"q":"原文逐語 100 字以内","ref":"YJ-xxx:投稿番号"}]}]}
- 抽出は本投稿に実在する語のみ。引用は原文逐語。日本語のみ（簡体字不可）。
- **引用は原文 character 単位のコピー＆ペースト**（単語途中での切捨て・省略記号での省略・改変・全角半角変換・空白除去は不可。15〜100字）。完全なコピーが取れない語は quotes を空配列にする。
- **出力本文に簡体字・中国語表記（的・实・网・时・长・门・话・语・们・这 等）が 1 文字でも出る項はその項を出力から削除**。
--- 本投稿窓（投稿番号 {PNO}）---
{BODY}"""


def jl(p: Path):
    if not p.is_file():
        return []
    out = []
    for l in p.read_bytes().decode("utf-8", "replace").splitlines():
        if not l.strip():
            continue
        try:
            r = json.loads(l)
        except Exception:
            continue
        if isinstance(r, dict) and "_meta" in r:
            continue
        out.append(r)
    return out


def main():
    (OUT / "extract").mkdir(parents=True, exist_ok=True)
    done = set()
    if PROG.is_file():
        done = {l.strip() for l in PROG.read_text(encoding="utf-8").splitlines() if l.strip()}
    cands = []
    for l in JUDGE.read_text(encoding="utf-8", errors="replace").splitlines():
        if not l.strip():
            continue
        try:
            r = json.loads(l)
        except Exception:
            continue
        if r.get("creative"):
            ref = str(r.get("ref", ""))
            if ":" in ref:
                uid, pno = ref.split(":", 1)
                cands.append((uid, pno))
    todo = [(u, p) for (u, p) in sorted(set(cands)) if f"{u}:{p}" not in done]
    print(f"[laneM3] cands={len(set(cands))} todo={len(todo)}", flush=True)
    ok = errs = tot_items = 0
    for i, (uid, pno) in enumerate(todo):
        key = f"{uid}:{pno}"
        try:
            sd, _meta = ex.unit_dir(uid)
            rows = jl(sd / "structured.jsonl")
            body = ""
            for r in rows:
                if str(r.get("post_no")) == str(pno):
                    body = str(r.get("body", ""))
                    break
            if not body:
                with PROG.open("a", encoding="utf-8") as fd:
                    fd.write(key + "\n")
                continue
            raw = None
            for att in range(6):
                try:
                    raw = ex.call_llm(
                        PROMPT.replace("{PNO}", str(pno)).replace("{BODY}", body[:46000]),
                        max_tokens=2200)
                    break
                except Exception:
                    time.sleep(5 * (2 ** att))
            data = ex.parse_json_lenient(raw) if raw else None
            items = []
            if isinstance(data, dict):
                for it in data.get("items", []):
                    if isinstance(it, dict) and str(it.get("term", "")).strip():
                        it.setdefault("src", {"uid": uid, "post_no": pno})
                        items.append(it)
            with (OUT / "extract" / f"{uid}_{pno}.jsonl").open("a", encoding="utf-8") as fd:
                for it in items:
                    fd.write(json.dumps(it, ensure_ascii=False) + "\n")
            with PROG.open("a", encoding="utf-8") as fd:
                fd.write(key + "\n")
            ok += 1
            tot_items += len(items)
            if (i + 1) % 10 == 0:
                print(f"[laneM3] {i + 1}/{len(todo)} ok={ok} err={errs} items={tot_items} last={key}", flush=True)
        except Exception as e:
            errs += 1
            print(f"[laneM3] ERR {key}: {type(e).__name__} {e}", flush=True)
            if errs >= 8:
                print("[laneM3] abort: 8 連続エラー", flush=True)
                return 1
    print(f"[laneM3] FINISH ok={ok} err={errs} items={tot_items}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
