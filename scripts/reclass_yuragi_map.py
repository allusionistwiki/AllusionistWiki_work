#!/usr/bin/env python3
"""既存分類ラベル → TAXONOMY.md v0.1 新体系の決定論マッピング（機械レーン・LLM 不使用）。

出力: work/yuragi/L1/runs/<ts>_l1map/mapped.jsonl
  1 行 1 ページ: {layer, slug, old, type, lane}
  - lane="mapped": 旧ラベルから新大分類へ決定論対応完了（小分類は v2 LLM レーンで付与）。
  - lane="llm":    旧ラベルが曖昧（作中実体・その他・混合型）→ LLM 再判定レーン行。
使い方: python scripts/reclass_yuragi_map.py
"""
import datetime as dt
import json
from pathlib import Path

CONTENT = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
L1 = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi/L1")

# TAXONOMY.md §6 対応表（entities）
ENT_MAP = {
    "人物": "人物", "種族・生物": "種族・生物", "生物": "種族・生物",
    "国・地域・場所": "場所", "場所": "場所",
    "組織・勢力": "組織・勢力", "団体": "組織・勢力",
    "物品・武具": "物品", "技・能力・方法": "技・能力・方法",
    "現象・出来事": "現象・出来事", "催事": "現象・出来事",
    "概念": "概念・思想", "制度": "概念・思想",
    "用語": "概念・思想",  # 狭義の用語は v2 で E8/E9 再判定可 → llm には流さない（major は安全側）
    "作品": "作中作品",
    "人物/種族・生物": "llm", "作品・メタ": "llm", "作中実体": "llm",
}
# §2 対応（works major）
WORK_MAP = {
    "短編・小説": "物語", "小説": "物語", "短編": "物語", "小説断片": "物語",
    "詩": "韻文", "歌詞": "韻文", "格言集": "韻文", "韻文・格言・謎かけ": "韻文",
    "設定文": "設定資料",
    "伝承文": "伝承・記録",
    "脚本": "脚本",
    "劇中作品": "劇中作品文", "劇中作品文(TCGカード・劇中ゲーム・劇中書物等の文面)": "劇中作品文",
    "販促文・宣伝文": "メタ・議論", "その他": "llm", "その他創作": "llm",
}
# §3 対応（allusion major）
AL_MAP = {
    "神話": "神話・宗教", "宗教": "神話・宗教",
    "文学": "文学",
    "人物": "歴史・人物", "歴史": "歴史・人物",
    "地理": "地理",
    "科学": "科学・技術",
    "ゲーム": "ゲーム・遊戯",
    "映像": "芸能", "音楽": "芸能",
    "ブランド": "ブランド・商品",
    "その他": "llm",
}


def fm_get(txt, key):
    import re
    m = re.search(rf'^{key}:\s*"?([^"\n]*)"?\s*$', txt[:2000], re.M)
    return m.group(1).strip() if m else ""


def main():
    ts = dt.datetime.now().strftime("%Y%m%dT%H%M")
    run_dir = L1 / "runs" / f"{ts}_l1map"
    run_dir.mkdir(parents=True)
    rows = []

    for layer, d, table in [("entities", "entities", ENT_MAP), ("works", "works", WORK_MAP)]:
        for p in sorted((CONTENT / d).glob("*.md")):
            if p.stem == "index":
                continue
            old = fm_get(p.read_bytes().decode("utf-8", "replace"), "type")
            new = table.get(old, "llm")
            rows.append({"layer": layer, "slug": p.stem, "old": old,
                         "type": "" if new == "llm" else new, "lane": "llm" if new == "llm" else "mapped"})

    import re
    for p in sorted((CONTENT / "allusion_entities").glob("*.md")):
        if p.stem == "index":
            continue
        head = p.read_bytes()[:4000].decode("utf-8", "replace")
        m = re.search(r"分類: ([^／\n]+)", head)
        old = m.group(1).strip() if m else ""
        new = AL_MAP.get(old, "llm")
        rows.append({"layer": "allusion_entities", "slug": p.stem, "old": old,
                     "type": "" if new == "llm" else new, "lane": "llm" if new == "llm" else "mapped"})

    out = run_dir / "mapped.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    stats = {}
    for r in rows:
        stats.setdefault(r["layer"], {"mapped": 0, "llm": 0})
        stats[r["layer"]]["llm" if r["lane"] == "llm" else "mapped"] += 1
    (run_dir / "run.json").write_text(json.dumps({
        "run_id": run_dir.name, "kind": "reclass-map-deterministic",
        "spec": "work/yuragi/TAXONOMY.md v0.1 §6",
        "source": "content/ frontmatter・本文分類ラベル（読み取りのみ・無改変）",
        "params": {"tables": "ENT_MAP/WORK_MAP/AL_MAP"}, "stats": stats,
        "next": "llm 行を classify_yuragi_entities_v2 系レーンで消化（pilot 収束後）",
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("RUN", run_dir.name, "rows=", len(rows))
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
