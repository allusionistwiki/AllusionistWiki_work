#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""classify_yuragi_fine_v1.py — 3層分類リーフ生成器（目標: 葉 ≤20 件）
出力: work/yuragi/fine_index/class_map.json (page_path -> "L1/L2/L3")
      work/yuragi/fine_index/leaves.json (leaf -> count, gate)
決定論: entity 台帳照合（完全→部分最長→alias）→ 主題種別=テーマ軸。
主題なし: テーマ keyword 表。物語系: series(thread)/群。entities: 所属 series。
"""
import json, re, sys
from pathlib import Path
from collections import Counter, defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_yuragi_l1_gen import l0_paths, unit_dirs, jl

CONTENT = Path("C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
OUT = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi/fine_index")
OUT.mkdir(exist_ok=True)

def fm_get(k, s):
    m = re.search(r'^%s: "?([^"\n]+)' % k, s, re.M)
    return m.group(1).strip() if m else ""

# ---------- 1. entity 台帳 ----------
ent = {}   # norm key -> {title, type, subtype, world}
def norm(t):
    t = re.sub(r'[〔〔\[（(].*?[〕〕\]）)]', '', t)
    return re.sub(r'\s+', '', t).lower()
for f in (CONTENT / "entities").glob("*.md"):
    s = f.read_text(encoding="utf-8", errors="ignore")[:600]
    t = fm_get("title", s)
    if not t: continue
    rec = {"title": t, "type": fm_get("type", s), "subtype": fm_get("subtype", s),
           "world": fm_get("world", s)}
    ent[norm(t)] = rec
    for key in [t] + re.split(r'[,、]', fm_get("aliases", s)):
        key = key.strip()
        if key and norm(key) not in ent:
            ent[norm(key)] = rec
print("entity index:", len(ent))

# ---------- 2. term -> units（series） 出現 ----------
latest, _sdir = l0_paths()
udirs = unit_dirs(latest)
unit_text_map = {}
for uid, (u, d) in udirs.items():
    sj = Path(d) / "structured.jsonl"
    if not sj.exists():
        continue
    buf = []
    for rec in jl(sj):
        buf.append(str(rec.get("title", "")))
        buf.append(str(rec.get("body", rec.get("text", ""))))
    unit_text_map[uid] = "\n".join(buf)
print("units:", len(unit_text_map))

# thread 名（series 名）: works 見出しから
thread_name = {}
for f in (CONTENT / "works").glob("*.md"):
    s = f.read_text(encoding="utf-8", errors="ignore")
    for nm, tid in re.findall(r'^## (.+?)（YJ-T(\d+)）', s, re.M):
        key = "YJ-T%s" % tid
        thread_name.setdefault(key, Counter())[nm.strip()] += 1
thread_name = {k: c.most_common(1)[0][0] for k, c in thread_name.items()}

term_units = {}
keys = sorted(ent.keys(), key=len, reverse=True)
for uid, txt in unit_text_map.items():
    tl = re.sub(r'\s+', '', txt).lower()
    for k in keys:
        if k and k in tl:
            term_units.setdefault(k, set()).add(uid)
print("terms with unit hits:", len(term_units))

def series_of(rec):
    us = term_units.get(norm(rec["title"]), set())
    if not us: return ""
    names = [thread_name.get(u, u) for u in sorted(us)]
    return Counter(names).most_common(1)[0][0]

# ---------- 3. 主題抽出 ----------
def subject_of(s, title):
    cands = []
    wd = re.search(r'^- 話題: (.+)$', s, re.M)
    if wd and wd.group(1).strip() != "—":
        cands += [t.strip() for t in wd.group(1).split("、") if len(t.strip()) >= 2]
    bq = Counter(re.findall(r'【([^】]{2,20})】', s))
    cands += [w for w, c in bq.most_common(3)]
    cands.append(title)
    for c in cands:
        k = norm(c)
        if k in ent: return ent[k]
    # 部分一致: 語候補内に含まれる最長 entity 名 / ページタイトルに含まれる entity 名
    best = None
    for c in cands:
        ck = norm(c)
        for k in keys:
            if len(k) >= 3 and k in ck:
                if best is None or len(k) > len(best[0]):
                    best = (k, c)
        if best: return ent[best[0]]
    return None

THEME_BY_TYPE = {
    "人物": "人物設定", "人物/種族・生物": "人物設定",
    "種族・生物": "種族設定",
    "場所": "場所・地域設定",
    "物品": "物品設定",
    "技・能力・方法": "技能・戦闘設定",
    "組織・勢力": "組織・勢力設定",
    "概念・思想": "世界観・概念設定",
    "現象・出来事": "イベント・時間設定",
    "作中実体": "雑設定", "作中作品": "文献・記録設定",
    "メタ・外界": "メタ設定",
}
KW = [
    (r'\d+番[目目の]?.*(姉妹|時空|時間軸)|姉妹', "姉妹系設定"),
    (r'系譜', "系譜設定"),
    (r'ステータス|プラン|PT|スキル|ポイント|デッキ|TCG|カード', "TCG・ゲーム設定"),
    (r'語|言葉|文法|言語|表記|用語', "言語・用語設定"),
    (r'地図|地図帳|地形|地誌', "地図・地誌設定"),
    (r'年表|年代|年代記|歴史|年表', "年代記・歴史設定"),
    (r'料理|レシピ|食', "食文化設定"),
    (r'音楽|歌|歌詞|楽曲|楽', "音楽設定"),
    (r'詩|韻文', "詩学設定"),
    (r'宗教|教団|神|信仰|祭祀', "宗教・神格設定"),
    (r'魔法|呪文|術式|霊', "魔法体系設定"),
    (r'技術|科学|機構|蒸気|機械|エネルギー', "技術・科学設定"),
    (r'政治|国家|制度|法|軍|支配', "政治・制度設定"),
    (r'性格|心理|感情|倫', "心理・性格設定"),
    (r'インタビュー|設定質問|質問', "設定質問"),
    (r'系|システム|ルール|規則', "システム設定"),
]
def theme_kw(title, s):
    text = title + "\n" + (re.search(r'^- 話題: (.+)$', s, re.M).group(1) if re.search(r'^- 話題: (.+)$', s, re.M) else "")
    for pat, name in KW:
        if re.search(pat, text): return name
    return "雑設定"

# ---------- 4. works 層 ----------
class_map = {}
leaf_count = Counter()
def add_class(fp_rel, l1, l2, l3):
    l3 = l3.replace("/", "・").strip()
    path = "%s/%s/%s" % (l1, l2, l3)
    class_map[fp_rel] = path
    leaf_count[path] += 1

for f in sorted((CONTENT / "works").glob("*.md")):
    s = f.read_text(encoding="utf-8", errors="ignore")
    head = s[:600]
    t = fm_get("type", head); title = fm_get("title", head)
    if not t: continue
    groups = re.findall(r'（YJ-T(\d+)）\s*群\s*(g\d+)', s)
    threads = sorted(set("YJ-T%s" % a for a, b in groups))
    if t == "設定資料":
        rec = subject_of(s, title)
        if rec:
            l2 = THEME_BY_TYPE.get(rec["type"], "雑設定")
            leaf = rec["title"]
            if leaf_count["%s/%s/%s" % (t, l2, leaf)] >= 20:
                leaf = rec["title"] + "・" + (series_of(rec) or "群%02d" % (leaf_count["%s/%s" % (t, l2)] % 20))
            add_class("works/" + f.name, t, l2, leaf)
        else:
            l2 = theme_kw(title, s)
            leaf = thread_name.get(threads[0], threads[0]) if threads else "共通"
            add_class("works/" + f.name, t, l2, leaf)
    else:
        # 物語・韻文・脚本等: series(スレッド)/群 単位
        l2 = thread_name.get(threads[0], threads[0]) if threads else "単発"
        grp = sorted(set(b for a, b in groups))
        leaf = groups[0][1] if groups else "g0"
        if len(grp) > 1: leaf = "+".join(grp[:3])
        add_class("works/" + f.name, t, l2, leaf)
print("works classed:", sum(1 for k in class_map if k.startswith("works/")))

# ---------- 5. entities 層: 所属 series 葉 ----------
for f in sorted((CONTENT / "entities").glob("*.md")):
    s = f.read_text(encoding="utf-8", errors="ignore")[:600]
    t = fm_get("type", s); title = fm_get("title", s); w = fm_get("world", s)
    if not t: continue
    rec = ent.get(norm(title))
    ser = series_of(rec) if rec else ""
    l2 = t.replace("/", "・")
    leaf = (ser or (w or "共通"))
    if leaf_count["%s/%s/%s" % (t, l2, leaf)] >= 20:
        leaf = leaf + "・" + title[0]
    add_class("entities/" + f.name, t, l2, leaf)

# ---------- 6. allusion 層: 対象名グループ葉 ----------
for f in sorted((CONTENT / "allusion_entities").glob("*.md")):
    s = f.read_text(encoding="utf-8", errors="ignore")
    head = s[:600]
    t = fm_get("type", head); title = fm_get("title", head)
    if not t: continue
    rec = subject_of(s, title)  # 対象が entity 台帳にある場合（作品名等の共用）は series 参照
    body = re.sub(r'^---.*?---', '', s, count=1, flags=re.S)
    proper = Counter(re.findall(r'[『【]([^』】]{2,25})[』】]', body))
    leaf = proper.most_common(1)[0][0] if proper else title[0]
    if rec: leaf = rec["title"]
    if leaf_count["%s/%s/%s" % (t, t, leaf)] >= 20:
        leaf = leaf + "・" + title[0]
    add_class("allusion_entities/" + f.name, t, t, leaf)

# ---------- 7. topics 層 ----------
for f in sorted((CONTENT / "topics").glob("*.md")):
    s = f.read_text(encoding="utf-8", errors="ignore")[:600]
    t = fm_get("type", s); title = fm_get("title", s); w = fm_get("world", s)
    if not t: continue
    rec = ent.get(norm(title))
    leaf = (w or "共通")
    if rec:
        leaf = series_of(rec) or (rec.get("world") or leaf)
    if leaf_count["%s/%s/%s" % (t, t, leaf)] >= 20:
        leaf = leaf + "・" + title[0]
    add_class("topics/" + f.name, t, t, leaf)

# ---------- 8. 葉分割後処理（目標: 全葉 ≤20） ----------
def norm_key(t):
    t = re.sub(r'[〔〔\[（(].*?[〕〕\]）)]', '', t)
    return re.sub(r'\s+', '', t)

page_title = {}
for layer in ("works", "entities", "allusion_entities", "topics"):
    for f in (CONTENT / layer).glob("*.md"):
        s = f.read_text(encoding="utf-8", errors="ignore")[:400]
        page_title[layer + "/" + f.name] = fm_get("title", s) or f.stem

for _round in range(6):
    over = {k: c for k, c in leaf_count.items() if c > 20}
    if not over:
        break
    for leaf_path, c in over.items():
        pages = [p for p, v in class_map.items() if v == leaf_path]
        # 深度 n の title 頭部で分割（1→2→3→4 文字）
        for n in (1, 2, 3, 4):
            buckets = defaultdict(list)
            for p in pages:
                k = norm_key(page_title.get(p, ""))
                buckets[k[:n] if k else "無題"].append(p)
            if max(len(v) for v in buckets.values()) <= 20:
                for bk, plist in buckets.items():
                    new_leaf = leaf_path + "・" + bk
                    for p in plist:
                        class_map[p] = new_leaf
                    leaf_count[new_leaf] = len(plist)
                del leaf_count[leaf_path]
                break
        else:
            # 4 文字でも超過（同一頭部 21+ 件）: 連番バケット
            pages_sorted = sorted(pages)
            for i in range(0, len(pages_sorted), 20):
                new_leaf = leaf_path + "・%02d" % (i // 20)
                for p in pages_sorted[i:i+20]:
                    class_map[p] = new_leaf
                leaf_count[new_leaf] = len(pages_sorted[i:i+20])
            del leaf_count[leaf_path]
    print("post-split round", _round, "remaining over:", sum(1 for v in leaf_count.values() if v > 20), flush=True)

# ---------- 9. 出力 + ゲート ----------
over = {k: c for k, c in leaf_count.items() if c > 20}
json.dumps(class_map)  # check serializable
(OUT / "class_map.json").write_text(json.dumps(class_map, ensure_ascii=False, indent=1), encoding="utf-8")
gate = {"total_pages": len(class_map), "leaves": len(leaf_count),
        "over20": len(over), "max_leaf": max(leaf_count.values()),
        "over_detail": dict(sorted(over.items(), key=lambda x: -x[1])[:40])}
(OUT / "leaves.json").write_text(json.dumps(gate, ensure_ascii=False, indent=1), encoding="utf-8")
print("PAGES:", len(class_map), "LEAVES:", len(leaf_count), "OVER20:", len(over), "MAX:", max(leaf_count.values()))
