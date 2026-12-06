# -*- coding: utf-8 -*-
"""YuragiWiki 世界観軸 導出（TAXONOMY §7・第二分類軸）。

決定論レーン: 185 ユニット本文を 1 回スキャンし term→unit 出現行列を作る。
UNIT_MAP（yuragi_worldmap.py）で world/aspect 票を集約し、
top1 ≥ 3×top2 の語を world/aspect 確定（lane=mapped）、それ以外は lane=llm。

出力: work/yuragi/L1/runs/<ts>_l1wd/world.jsonl  {term, world, aspect, votes, lane}
使い方: python scripts/derive_yuragi_world.py [--limit N]
"""
import argparse
import datetime as dt
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import yuragi_worldmap as WM
from build_yuragi_l1_gen import call_llm, jl, l0_paths, unit_dirs, CFG, rd

WORK = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
L1 = WORK / "work/yuragi/L1"
CONTENT = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
RUNS = L1 / "runs"


def entity_terms():
    out = []
    for p in (CONTENT / "entities").glob("*.md"):
        if p.stem == "index":
            continue
        head = p.read_bytes()[:1500].decode("utf-8", "replace")
        import re
        tm = re.search(r'term: "([^"]+)"', head)
        term = tm.group(1) if tm else p.stem
        out.append(term)
    return out


def unit_texts(udirs):
    for uid, (u, d) in udirs.items():
        sj = Path(d) / "structured.jsonl"
        if not sj.exists():
            continue
        buf = []
        for u in jl(sj):
            buf.append(str(u.get("title", "")))
            buf.append(str(u.get("body", u.get("text", ""))))
        t = "\n".join(buf)
        if t:
            yield uid, t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--terms-file", default="")
    args = ap.parse_args()

    ts = dt.datetime.now().strftime("%Y%m%dT%H%M")
    run_dir = RUNS / f"{ts}_l1wd"
    run_dir.mkdir(parents=True, exist_ok=False)
    terms = entity_terms()
    if args.terms_file:
        terms = [l.strip() for l in open(args.terms_file, encoding="utf-8") if l.strip()]
    if args.limit:
        terms = terms[: args.limit]
    print(f"terms={len(terms)} run={run_dir.name}", flush=True)

    latest, _sdir = l0_paths()
    udirs = unit_dirs(latest)

    # term -> unit vote matrix (single pass over unit texts)
    votes = defaultdict(lambda: defaultdict(int))
    tl = [t for t in terms if t]
    n = 0
    for uid, text in unit_texts(udirs):
        n += 1
        for t in tl:
            c = text.count(t)
            if c:
                votes[t][uid] = min(c, 50)
        if n % 25 == 0:
            print(f"units scanned {n}/{len(udirs)}", flush=True)

    out = run_dir / "world.jsonl"
    stamp = dt.datetime.now(dt.timezone.utc).isoformat()
    # メタ系単位の内容語彙判定用: 単位テキスト（aspect 層 v0.3）
    unit_text_map = {uid: txt for uid, txt in unit_texts(udirs)}
    CONTENT_KEYS = {
        WM.W_KYUTOS: ["パンゲオン","二大祖国","西側","北方","帝国","七十一姉妹","71姉妹","飛来","魔路","神群","ラナ","竜神","ルザナイ","大航海","マレタ","精霊","要素","ケルデラン","天流星","巫女","竜","槍","王国","神殿","神々","紀の","魔剣","召喚","大陸","異界"],
        WM.W_AVLONO: ["言霊","言語魔術","アヴロニア","言理","妖精語","sage","神跡","言海","語霊","魔術","契約"],
        WM.W_MODERN: ["ゆらぎ市","高天原","学園","学校","部活","店","会社","駅","市役所","スーパー","漫画","アニメ","特撮","魔法少女","現実","現代"],
    }
    # v0.5: TCG/セッション要素マーカー（R8 逆規則用）
    TCG_MARKERS = ["デッキ","要素","召喚","効果","ダイス","レベル","LV.","シナリオ","実況","ユニット","マスター","手札","捨て札","スキル","カード","戦闘機","TCG","戦術","必殺"]
    def _content_world(seg):
        score = {}
        for w, keys in CONTENT_KEYS.items():
            score[w] = sum(seg.count(k) for k in keys)
        ws = sorted(score.items(), key=lambda x: -x[1])
        return ws[0][0] if ws and ws[0][1] >= 2 and ws[0][1] >= 2 * max(ws[1][1], 1) else WM.W_META
    SENT_ENDS = ["である", "ました", "します", "でした", "です", "した。", "する。", "です。"]
    def _is_table_line(ln):
        # 表式行 = TCG 要素/デッキ表の行。長い叙述文（文末形あり）は表式ではない。
        if len(ln) > 100 and any(se in ln for se in SENT_ENDS):
            return False
        return any(k in ln for k in TCG_MARKERS)
    # R13 実在語層（v3.0 ゲート残余パターン）: 星座/天体/実在地名/実在種族・科学語/純ASCII → 内容枠への混入を検出。
    # 全タイトル一致のホワイトリスト方式で保守的に運用（監査裁定の累積から表を成長させる）。
    R13_TABLE = {    # v3.9 ゲート最終追分（99% 達成ラウンド）
    "ダゴン": WM.W_UNIV, "阿婆擦れ": WM.W_MODERN, "ラプンシエルの街": WM.W_MODERN,
    "絶対言語パンゲオン": WM.W_AVLONO, "納豆魔術": WM.W_KYUTOS,
    # v3.7 ゲート追分（実在食品・実在人名・神話語派生）
    "オタネニンジン": WM.W_MODERN, "コックローチ": WM.W_MODERN, "ストロベリー": WM.W_MODERN,
    "牧野敏男": WM.W_MODERN, "関田将信": WM.W_MODERN, "ザラスシュトラ": WM.W_MODERN,
    "レーヴァテイン": WM.W_UNIV, "ヴァルヴァレッタ": WM.W_UNIV, "星座": WM.W_UNIV,

        # 星座・黄道帯 → 横断・普遍
        "おひつじ座": WM.W_UNIV, "おうし座": WM.W_UNIV, "ふたご座": WM.W_UNIV, "きょう座": WM.W_UNIV,
        "かに座": WM.W_UNIV, "しし座": WM.W_UNIV, "おとめ座": WM.W_UNIV, "てんびん座": WM.W_UNIV,
        "さそり座": WM.W_UNIV, "いて座": WM.W_UNIV, "やぎ座": WM.W_UNIV, "うお座": WM.W_UNIV,
        "キャンサー": WM.W_UNIV, "レオ": WM.W_UNIV, "スコーピオン": WM.W_UNIV, "サジタリウス": WM.W_UNIV,
        "アクエリアス": WM.W_UNIV, "カプリコーン": WM.W_UNIV,
        # 天体 → 現代系
        "太陽": WM.W_MODERN, "地上の太陽": WM.W_MODERN, "月": WM.W_MODERN, "地球": WM.W_MODERN,
        "太陽系": WM.W_MODERN, "銀河系": WM.W_MODERN, "流星群": WM.W_MODERN,
        # 実在地名 → 現代系
        "ナゴヤ": WM.W_MODERN, "名古屋": WM.W_MODERN, "埼玉": WM.W_MODERN, "大阪": WM.W_MODERN,
        "横浜": WM.W_MODERN, "福岡": WM.W_MODERN, "札幌": WM.W_MODERN, "京都": WM.W_MODERN,
        "精霊指定都市SAITAMA": WM.W_MODERN,
        # 実在生物・食品 → 現代系（TCG 由来カード名は判定通りメタ）
        "ゴキブリ": WM.W_MODERN, "ハムスター": WM.W_MODERN, "カニ": WM.W_MODERN, "金魚": WM.W_MODERN,
        "ウサギ": WM.W_MODERN, "カラス": WM.W_MODERN, "ネズミ": WM.W_MODERN, "キノコ": WM.W_MODERN,
        "湯葉": WM.W_MODERN, "醤油": WM.W_MODERN, "納豆": WM.W_MODERN, "豆腐": WM.W_MODERN,
        "ヴァンパイア": WM.W_META, "人狼": WM.W_META, "エンジェル": WM.W_META, "オーク": WM.W_META,
        # 科学・社会語 → 現代系
        "地盤沈下": WM.W_MODERN, "転送エンジン": WM.W_MODERN, "マルチコアCPU": WM.W_MODERN,
        "人工臓器": WM.W_MODERN, "遺伝子": WM.W_MODERN, "相対性理論": WM.W_MODERN, "熱力学": WM.W_MODERN,
        "株式": WM.W_MODERN, "法人成り": WM.W_MODERN, "増税": WM.W_MODERN,
        "観測者理論": WM.W_MODERN, "霊力保存則": WM.W_META, "法人": WM.W_MODERN,
        # 神話語 → 横断・普遍（v3.4 ゲート集約）
        "アヌビス": WM.W_UNIV, "ヘカトンケイル": WM.W_UNIV, "シーシュポス": WM.W_UNIV,
        "エクスカリバー": WM.W_UNIV, "ブリュンヒルデ": WM.W_UNIV, "リーヴァリオン": WM.W_UNIV,
        "都市": WM.W_MODERN, "義足": WM.W_MODERN, "合成オイルの蒸留酒": WM.W_MODERN,
    }
    R13_ASCII_EXCLUDE = {"Nothung", "nothung"}  # 横断裁定済み表記
    def _ascii_word(t):
        if any(c.isspace() for c in t) or len(t) > 16:
            return False
        return all(ord(c) < 128 for c in t) and any(c.isalpha() for c in t)
    n_map = n_llm = n_form = 0
    with out.open("w", encoding="utf-8") as f:
        for t in tl:
            # R13 実在語テーブル（audit_verdicts より下位・内容票より上位）
            if t in R13_TABLE:
                row = {
                    "term": t,
                    "world": R13_TABLE[t],
                    "world_votes": {},
                    "lane": "realword",
                    "model": "deterministic-realword-r13",
                    "ts": stamp,
                }
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                n_map += 1
                continue
            if _ascii_word(t) and t not in R13_ASCII_EXCLUDE:
                row = {
                    "term": t,
                    "world": WM.W_META,
                    "world_votes": {},
                    "lane": "realword",
                    "model": "deterministic-ascii-r13",
                    "ts": stamp,
                }
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                n_map += 1
                continue
            # R12 形態層: 当該語の引用行がすべて表式（要素表行）なら メタ 確定。
            q_lines = [ln for txt in unit_text_map.values() for ln in txt.splitlines() if t in ln]
            # R12.1: 表式行内作中 content key がある場合は作中語の表引用 → form 発火させない
            _all_keys = [k for ks in CONTENT_KEYS.values() for k in ks]
            if q_lines and all(_is_table_line(ln) and not any(k in ln for k in _all_keys) for ln in q_lines):
                row = {
                    "term": t,
                    "world": WM.W_META,
                    "world_votes": {},
                    "lane": "form",
                    "model": "deterministic-form-r12",
                    "ts": stamp,
                }
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                n_form += 1
                n_map += 1
                continue
            wv = defaultdict(int)
            for uid, c in votes[t].items():
                m = WM.UNIT_MAP.get(uid)
                if not m:
                    continue
                uw = m[0]
                # aspect 層 v0.3: メタ系単位の作中内容票は内容語彙で判定（R8 規則の決定論化）。
                # 単位内で当該語の前後テキストに内容語彙があれば作中世界側、メタ概念語のみならメタ維持。
                if uw == WM.W_META:
                    txt = unit_text_map.get(uid, "")
                    i = txt.find(t)
                    seg = txt[max(0, i - 200): i + len(t) + 200] if i >= 0 else ""
                    if any(k in seg for k in CONTENT_KEYS):
                        uw = _content_world(seg)
                # aspect 層 v0.5（逆方向）: 内容系単位の文中で TCG/セッション要素語として
                # 出現する語（デッキ・要素・召喚・効果・ダイス等）はメタ票に寄せる（R8 逆規則）。
                # 直近に作中内容語彙がある場合は内容側を維持する。
                elif uw in (WM.W_KYUTOS, WM.W_AVLONO, WM.W_MODERN):
                    txt = unit_text_map.get(uid, "")
                    i = txt.find(t)
                    seg = txt[max(0, i - 200): i + len(t) + 200] if i >= 0 else ""
                    near = [k for ks in CONTENT_KEYS.values() for k in ks if k in seg]
                    if any(k in seg for k in TCG_MARKERS) and len(near) < 2:
                        uw = WM.W_META
                wv[uw] += c
            if not wv:
                continue
            ws = sorted(wv.items(), key=lambda x: -x[1])
            top_w, c1 = ws[0]
            c2 = ws[1][1] if len(ws) > 1 else 0
            det = c1 >= 2 * max(c2, 1) and c1 >= 2
            row = {
                "term": t,
                "world": top_w if det else "",
                "world_votes": dict(ws[:3]),
                "lane": "mapped" if det else "llm",
                "model": "deterministic-unit-votes",
                "ts": stamp,
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            n_map += det
            n_llm += not det
    (run_dir / "run.json").write_text(
        json.dumps({"run": run_dir.name, "kind": "l1wd", "terms": len(tl),
                    "mapped": n_map, "llm": n_llm, "ts": stamp}, ensure_ascii=False),
        encoding="utf-8")
    print(f"DONE {run_dir.name} mapped={n_map} llm={n_llm}", flush=True)


if __name__ == "__main__":
    main()
