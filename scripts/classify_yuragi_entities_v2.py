#!/usr/bin/env python3
"""ゆらぎ実体 二階級分類 v2 — TAXONOMY.md §1 に従い entities 層を 大分類/小分類+aspect 判定。

使い方: python scripts/classify_yuragi_entities_v2.py --limit 100 [--min-count 1] [--workers 1]
  - 対象: content/entities/*.md の frontmatter type="作中実体"（未分類）を count 降順で limit 件。
  - 出力: work/yuragi/L1/runs/<ts>_l1rc/reclass_v2.jsonl  1 行 1 語:
      {term, count, type, subtype, standalone, aspect_of, merge_candidate, note, model, ts}
  - checkpoint: 同名 .progress.jsonl（resume 自動）。Strata 単一スロット直列（workers=1 既定）。
  - pilot 完了後は全件実読監査（EDITING.md §7）。latest.txt は pilot 収束・監査合格後に更新（自動ではない）。
"""
import argparse
import datetime as dt
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_yuragi_l1_gen import call_llm, jl, l0_paths, unit_dirs, term_context, CFG  # noqa: E402

CONTENT = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
L1 = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi/L1")

MAJORS = {
    "人物": ["登場人物", "神・神格", "称号・異名", "集団愛称"],
    "種族・生物": ["種族・民族", "個体生物", "動植物・微生物"],
    "組織・勢力": ["国家・王朝・政府", "軍・騎士団", "企業・商組合", "宗教・教団", "学派・流派", "一味・組"],
    "場所": ["宇宙・世界・次元", "地域・領土", "集落・都市", "建造物・施設", "天体"],
    "物品": ["武器", "武具・衣装・装飾", "魔道具・遺物・機器", "消耗品・食物", "通貨・証", "乗り物"],
    "技・能力・方法": ["魔法・呪文", "武術・剣技", "能力・性質", "スキル・ゲーム機構", "技術・工法"],
    "現象・出来事": ["事件", "戦争・動乱", "災害・怪異", "儀礼・祭事"],
    "概念・思想": ["世界構造", "法則・原理", "価値・情念", "固有名詞化用語"],
    "言語": ["言語・文字", "造語体系"],
    "作中作品": ["書物・文献", "遊戯・カード", "音楽・歌", "映像・記録媒体"],
    "メタ・外界": ["第四wall 存在", "参加者活動", "系そのもの"],
}
VALID = {f"{m}/{s}" for m, subs in MAJORS.items() for s in subs}


def taxonomy_prompt():
    lines = ["大分類/小分類（この 1 組だけを出力）:"]
    for m, subs in MAJORS.items():
        lines.append(f"- {m}: {' / '.join(subs)}")
    lines.append(
        "判定順: ①行為主体→人物 ②種・生態→種族・生物 ③制度集団→組織・勢力 ④空間→場所 "
        "⑤物→物品 ⑥発動使用→技・能力・方法 ⑦時所のイベント→現象・出来事 ⑧体系化思想→概念・思想 "
        "⑨言語→言語 ⑩作中の創作物→作中作品 ⑪系外（BBS/Wiki/参加者/系そのもの）→メタ・外界。\n"
        "規則（v0.2・全件実読監査由来・必須遵守）:\n"
        "R1 神々の集合語（〜神群型）は 人物/集団愛称。宗教・教団は信仰組織のみに使う。\n"
        "R2 語そのものが人名（英雄・魔王・姉妹の一員等）は 人物/登場人物。崇拝・祭祀記述のある神格のみ 神・神格。"
        "称号・異名は語そのものが呼称（蔑称・二つ名）の場合だけ。\n"
        "R3 創世・祭祀対象として語られる存在は 神・神格 優先、生態記述のみなら 個体生物。\n"
        "R4 文脈が武器・道具・所有物として使用を記述する語は 物品（魔法記述は 技・能力・方法）。\n"
        "R5 多義語（人物兼物品等）は記述密度で主対象を採り、短メモに『多義: 他usage…』と必ず注記する。\n"
        "R6 表記ゆれ（長音・中点・カナ差異）で同一実体の別名義があれば統合候補に必須記録。\n"
        "R7 果実・植物・菌の記述は 種族・生物/動植物・微生物。\n"
        "R8 騎士団・組合・教団など組織として結成された集団は 組織・勢力 の対応小分類（集団愛称は神群・姉妹・一族・民等の系内存在の呼称群に限定）。\n"
        "R9 実在の作品・組織・賞・時代・実在人物（BBS 参加者・ネット名義を含む）は メタ・外界（小分類 実作・現実参照／参加者活動）。作中世界で制作された創作物のみ 作中作品。\n"
        "R10 語が一般名詞としてのみ使われている場合は 未判定（非实体）とし無理に分類しない。多義語は注記と同一の物を分類結果にも反映する（表記ゆれ・別名がある場合は merge_candidate に列挙）。\n"
        "R11 時代・期・時代区分は 現象・出来事 の小分類（時代）。場所ではない。\n"
        "R12 国・王国・帝国・連邦は 組織・勢力/国家・王朝・政府。領域・地理として語られる場合のみ 場所。メタファー表現・詩的フレーズは 言語/比喩表現。\n"
        "type と subtype は提示済み列挙リストの文字列と逐語一致で出力（区切り・略称禁止）。\n"
        "- 人物の愛剣・固有技・称号は aspect_of に親の語。\n"
        "- 一般名詞で記述内容が世界固有化されていない語・実在のみの語は 大分類=非实体。\n"
        "- 小分類は上記リストから 1 つ。迷うなら最も狭い方、どうしても不可なら小分類=未判定。\n"
        "出力規定: 1 語 1 行、`語: 大分類/小分類|独立|親=...|統合候補=...|短メモ` 形式。\n"
        "独立=常時「独立」。aspect の場合 親=<その人物の語>。親・候補なしは空。余文・番号・見出し禁止。"
    )
    return "\n".join(lines)


def load_unclassified(limit, min_count, all_mode=False):
    terms = []
    for p in CONTENT.glob("entities/*.md"):
        if p.stem == "index":
            continue
        head = p.read_bytes()[:1200].decode("utf-8", "replace")
        if not all_mode and 'type: "作中実体"' not in head:
            continue
        import re
        tm = re.search(r'term: "([^"]+)"', head)
        ct = re.search(r'count: (\d+)', head)
        term = tm.group(1) if tm else p.stem
        count = int(ct.group(1)) if ct else 1
        if count >= min_count:
            terms.append({"term": term, "count": count})
    terms.sort(key=lambda x: (-x["count"], x["term"]))
    return terms[:limit]


def parse_line(line):
    line = line.strip().lstrip("0123456789. 、)（(「")
    if ":" not in line and "：" not in line:
        return None
    sep = "：" if "：" in line else ":"
    term, rest = line.split(sep, 1)
    term = term.strip().strip("「」『』\"'")
    parts = [p.strip() for p in rest.split("|")]
    combo = parts[0] if parts else ""
    rec = {"term": term, "type": "", "subtype": "", "standalone": True,
           "aspect_of": "", "merge_candidate": "", "note": ""}
    if combo.startswith("非实体"):
        rec["type"], rec["subtype"] = "非实体", ""
    elif "/" in combo:
        m, s = combo.split("/", 1)
        rec["type"], rec["subtype"] = m.strip(), s.strip()
    else:
        rec["type"] = combo
    for p in parts[1:]:
        if p.startswith("親="):
            rec["aspect_of"] = p[2:].strip()
            rec["standalone"] = False
        elif p.startswith("統合候補="):
            rec["merge_candidate"] = p[5:].strip()
        elif p not in ("独立",):
            rec["note"] = p
    return rec


def classify_batch(batch, udirs, prompt_head):
    parts = []
    for t in batch:
        ctx = term_context(t["term"], udirs)
        parts.append(f"### 語「{t['term']}」（登場 {t['count']} 件）\n" + "\n".join(ctx[:8]))
    resp = call_llm(prompt_head + "\n=== 語句と出現文脈 ===\n" + "\n\n".join(parts), max_tokens=2500)
    out = {}
    for ln in resp.splitlines():
        rec = parse_line(ln)
        if rec and rec["term"]:
            out[rec["term"]] = rec
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--terms-file", default="", help="1語1行の語リスト（指定時は対象選択を置き換え）")
    ap.add_argument("--min-count", type=int, default=1)
    ap.add_argument("--all", action="store_true", help="現 type によらず対象化（再判定レーン）")
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args()

    ts = dt.datetime.now().strftime("%Y%m%dT%H%M")
    run_dir = L1 / "runs" / f"{ts}_l1rc"
    run_dir.mkdir(parents=True)
    out_path = run_dir / "reclass_v2.jsonl"
    prog = run_dir / ".progress.jsonl"

    done = set()
    if prog.exists():
        for l in prog.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(l)["term"])
            except Exception:
                pass

    terms = [t for t in load_unclassified(args.limit, args.min_count, args.all) if t["term"] not in done]
    if args.terms_file:
        ft = [l.strip() for l in open(args.terms_file, encoding="utf-8") if l.strip()]
        terms = [t for t in terms if t["term"] in ft]
    print(f"target={len(terms)} already_done={len(done)} run={run_dir.name}", flush=True)
    if not terms:
        return
    latest, _sdir = l0_paths()
    udirs = unit_dirs(latest)
    prompt_head = taxonomy_prompt()
    batches = [terms[i:i + 8] for i in range(0, len(terms), 8)]
    lock = threading.Lock()
    n_ok = 0

    def work(b):
        nonlocal n_ok
        res = classify_batch(b, udirs, prompt_head)
        with lock:
            with prog.open("a", encoding="utf-8") as f:
                for t in b:
                    rec = res.get(t["term"])
                    if rec is None:
                        rec = {"term": t["term"], "type": "解析不能", "subtype": "",
                                "standalone": True, "aspect_of": "", "merge_candidate": "",
                                "note": "no-line"}
                    rec.update({"count": t["count"], "model": CFG["model"],
                                "ts": dt.datetime.now().isoformat(),
                                "spec": "TAXONOMY.md v0.4"})
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    n_ok += 1
            print(f"batch {b[0]['term']}..{b[-1]['term']} ok={len(res)}/{len(b)}", flush=True)

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        list(ex.map(work, batches))

    out_path.write_text(prog.read_text(encoding="utf-8"), encoding="utf-8")
    run_json = {
        "run_id": run_dir.name, "kind": "reclass-entities-v2-pilot",
        "spec": "work/yuragi/TAXONOMY.md v0.1",
        "derived_from": "content/entities frontmatter (type=作中実体, run 20261119T2042_l1en 由来層)",
        "model": CFG["model"], "params": {"limit": args.limit, "batch": 8, "workers": args.workers},
        "items": n_ok, "started": ts,
        "next": "全件実読監査（EDITING.md §7）→ 規則改修 → 全コーパス",
    }
    (run_dir / "run.json").write_text(json.dumps(run_json, ensure_ascii=False, indent=1), encoding="utf-8")
    print("DONE", run_dir.name, "items=", n_ok, flush=True)


if __name__ == "__main__":
    main()
