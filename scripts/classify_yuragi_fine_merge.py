#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""classify_yuragi_fine_merge.py — LLM 全件実読裁定を権威として class_map を再生成
優先: fine_llm/*.jsonl（LLM 裁定）> 決定論（subject_of/keyword/series 票）。
出力: fine_index/class_map.json（v56 用・LLM 版）, quality.json（解決率）
葉 ≤20 ゲート分割は v1 と同一ロジック。
"""
import json, re, sys
from pathlib import Path
from collections import Counter, defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_yuragi_l1_gen import l0_paths, unit_dirs

CONTENT = Path("C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
BASE = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi")
OUT = BASE / "fine_index"
LLM = BASE / "fine_llm"

L2_VOCAB = set(("人物設定,場所・地域設定,物品設定,技能・戦闘設定,種族設定,組織・勢力設定,"
    "世界観・概念設定,イベント・時間設定,言語・用語設定,地図・地誌設定,年代記・歴史設定,"
    "食文化設定,音楽設定,詩学設定,宗教・神格設定,魔法体系設定,技術・科学設定,"
    "政治・制度設定,心理・性格設定,TCG・ゲーム設定,系譜設定,姉妹系設定,設定質問,"
    "文献・記録設定,メタ設定,雑設定").split(","))

def fm_get(k, s):
    m = re.search(r'^%s: "?([^"\n]+)' % k, s, re.M)
    return m.group(1).strip() if m else ""

def norm(t):
    t = re.sub(r'[〔\[（(].*?[〕\]）)]', '', t)
    return re.sub(r'\s+', '', t).lower()

def src_series(s):
    m = re.search(r'/raw/[^\s)"\]]*?/(\d{3}_)?([^/]+?)/p\d', s)
    if not m:
        return "単発"
    nm = m.group(2).strip()
    return nm if len(nm) >= 2 else "単発"

# entity 台帳
ent = {}
for f in (CONTENT / "entities").glob("*.md"):
    s = f.read_text(encoding="utf-8", errors="ignore")[:600]
    t = fm_get("title", s)
    if not t:
        continue
    ent[norm(t)] = {"title": t, "type": fm_get("type", s), "world": fm_get("world", s)}
    for a in re.split(r'[,、]', fm_get("aliases", s)):
        a = a.strip()
        if a and norm(a) not in ent:
            ent[norm(a)] = ent[norm(t)]
keys = sorted(ent.keys(), key=len, reverse=True)

# series
thread_name = {}
for f in (CONTENT / "works").glob("*.md"):
    s = f.read_text(encoding="utf-8", errors="ignore")
    for nm, tid in re.findall(r'^## (.+?)（YJ-T(\d+)）', s, re.M):
        thread_name.setdefault("YJ-T" + tid, Counter())[nm.strip()] += 1
thread_name = {k: c.most_common(1)[0][0] for k, c in thread_name.items()}
series_names = set(thread_name.values())

# 決定論 series（v0.5 相当: entity 本文照合は重いので term_units 票を使わず LLM 空時は world 葉へ）
def load_jsonl(name):
    recs = {}
    p = LLM / name
    if p.is_file():
        for ln in p.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(ln)
            except Exception:
                continue
            if r.get("slug"):
                recs[r["slug"]] = r
    return recs

llm_w = load_jsonl("works.jsonl")
llm_e = load_jsonl("entities.jsonl")
llm_a = load_jsonl("allusion.jsonl")
llm_t = load_jsonl("topics.jsonl")
print("llm rows:", len(llm_w), len(llm_e), len(llm_a), len(llm_t))

THEME_BY_TYPE = {
    "人物": "人物設定", "人物/種族・生物": "人物設定", "種族・生物": "種族設定",
    "場所": "場所・地域設定", "物品": "物品設定", "技・能力・方法": "技能・戦闘設定",
    "組織・勢力": "組織・勢力設定", "概念・思想": "世界観・概念設定",
    "現象・出来事": "イベント・時間設定", "作中実体": "雑設定", "作中作品": "文献・記録設定",
    "メタ・外界": "メタ設定",
}
KW = [(r'\d+番[目目の]?.*(姉妹|時空|時間軸)|姉妹', "姉妹系設定"), (r'系譜', "系譜設定"),
      (r'ステータス|プラン|PT|スキル|ポイント|デッキ|TCG|カード', "TCG・ゲーム設定"),
      (r'語|言葉|文法|言語|表記|用語', "言語・用語設定"), (r'地図|地形|地誌', "地図・地誌設定"),
      (r'年表|年代|歴史', "年代記・歴史設定"), (r'料理|レシピ|食', "食文化設定"),
      (r'音楽|歌詞|楽曲', "音楽設定"), (r'宗教|教団|神格|信仰', "宗教・神格設定"),
      (r'魔法|呪文|術式', "魔法体系設定"), (r'技術|科学|機械|エネルギー', "技術・科学設定"),
      (r'政治|国家|制度|法|軍', "政治・制度設定")]

class_map, leaf_count = {}, Counter()
quality = Counter()

def add_class(rel, l1, l2, l3):
    l3 = l3.replace("/", "・").strip()
    path = "%s/%s/%s" % (l1, l2, l3)
    class_map[rel] = path
    leaf_count[path] += 1

# ---- works: LLM 権威 ----
for f in sorted((CONTENT / "works").glob("*.md")):
    s = f.read_text(encoding="utf-8", errors="ignore")
    head = s[:600]
    t = fm_get("type", head)
    if not t:
        continue
    rec = llm_w.get(f.stem, {})
    groups = re.findall(r'（YJ-T(\d+)）\s*群\s*(g\d+)', s)
    threads = sorted(set(thread_name.get("YJ-T" + a, "YJ-T" + a) for a, b in groups))
    if t == "設定資料":
        subj = rec.get("subject", "")
        if not subj:  # LLM 無 決定論 fallback: subject 照合
            wd = re.search(r'^- 話題: (.+)$', s, re.M)
            hay = norm(fm_get("title", head) + " " + (wd.group(1) if wd else ""))
            for k in keys:
                if len(k) >= 3 and k in hay:
                    subj = ent[k]["title"]
                    break
        l2 = rec.get("l2", "")
        if l2 not in L2_VOCAB:
            hay2 = fm_get("title", head)
            l2 = ""
            for pat, nm in KW:
                if re.search(pat, hay2):
                    l2 = nm
                    break
            if not subj and not l2:
                l2 = "雑設定"
            if not l2:
                l2 = THEME_BY_TYPE.get(ent.get(norm(subj), {}).get("type", ""), "雑設定")
        if subj:
            leaf = ent.get(norm(subj), {}).get("title", subj)
            quality["works_subject"] += 1
        else:
            leaf = threads[0] if threads else "共通"
            quality["works_no_subject"] += 1
        add_class("works/" + f.name, t, l2, leaf)
    else:
        l2 = threads[0] if threads else src_series(s)
        leaf = groups[0][1] if groups else "g0"
        add_class("works/" + f.name, t, l2, leaf)
        if not threads and l2 != "単発":
            quality["works_src_series"] += 1

# ---- entities: LLM series 権威 ----
for f in sorted((CONTENT / "entities").glob("*.md")):
    s = f.read_text(encoding="utf-8", errors="ignore")[:600]
    t = fm_get("type", s)
    w = fm_get("world", s)
    if not t:
        continue
    rec = llm_e.get(f.stem, {})
    ser = rec.get("series", "")
    if ser in series_names:
        leaf = ser
        quality["ent_series_llm"] += 1
    else:
        leaf = w or "共通"
        quality["ent_series_fallback"] += 1
    add_class("entities/" + f.name, t, t.replace("/", "・"), leaf)

# ---- allusion: LLM 対象名 権威 ----
for f in sorted((CONTENT / "allusion_entities").glob("*.md")):
    s = f.read_text(encoding="utf-8", errors="ignore")
    head = s[:600]
    t = fm_get("type", head)
    if not t:
        continue
    rec = llm_a.get(f.stem, {})
    tgt = rec.get("target", "")
    if tgt:
        leaf = tgt
        quality["al_target_llm"] += 1
    else:
        body = re.sub(r'^---.*?---', '', s, count=1, flags=re.S)
        proper = Counter(re.findall(r'[『【]([^』】]{2,25})[』】]', body))
        leaf = proper.most_common(1)[0][0] if proper else "共通"
        quality["al_target_fallback"] += 1
    add_class("allusion_entities/" + f.name, t, t, leaf)

# ---- topics: LLM series/横断 権威 ----
for f in sorted((CONTENT / "topics").glob("*.md")):
    s = f.read_text(encoding="utf-8", errors="ignore")[:600]
    t = fm_get("type", s)
    w = fm_get("world", s)
    if not t:
        continue
    rec = llm_t.get(f.stem, {})
    ser = rec.get("series", "")
    leaf = ser if ser in series_names else (w or "横断")
    add_class("topics/" + f.name, t, t, leaf)

# ---- 監査裁定（最高優先・v1 ゲート major 5件） ----
fv_path = OUT / "fine_verdicts.json"
if fv_path.is_file():
    fv = json.loads(fv_path.read_text(encoding="utf-8"))
    n_applied = 0
    for rel, cls in fv.items():
        if rel in class_map:
            old = class_map[rel]
            leaf_count[old] -= 1
            if leaf_count[old] <= 0:
                del leaf_count[old]
            class_map[rel] = cls
            leaf_count[cls] += 1
            n_applied += 1
    quality["audit_verdicts_applied"] = n_applied
    print("audit verdicts applied:", n_applied, flush=True)

# ---- 葉分割後処理（v1 と同一） ----
page_title = {}
for layer in ("works", "entities", "allusion_entities", "topics"):
    for f in (CONTENT / layer).glob("*.md"):
        s = f.read_text(encoding="utf-8", errors="ignore")[:400]
        page_title[layer + "/" + f.name] = fm_get("title", s) or f.stem

def norm_key(t):
    t = re.sub(r'[〔\[（(].*?[〕\]）)]', '', t)
    return re.sub(r'\s+', '', t)

over = {k: c for k, c in leaf_count.items() if c > 20}
for _round in range(6):
    over = {k: c for k, c in leaf_count.items() if c > 20}
    if not over:
        break
    for leaf_path, c in over.items():
        pages = [p for p, v in class_map.items() if v == leaf_path]
        for n in (1, 2, 3, 4):
            buckets = defaultdict(list)
            for p in pages:
                k = norm_key(page_title.get(p, ""))
                buckets[k[:n] if k else "無題"].append(p)
            if max(len(v) for v in buckets.values()) <= 20:
                for bk, plist in buckets.items():
                    nl = leaf_path + "・" + bk
                    for p in plist:
                        class_map[p] = nl
                    leaf_count[nl] = len(plist)
                del leaf_count[leaf_path]
                break
        else:
            ps = sorted(pages)
            for i in range(0, len(ps), 20):
                nl = leaf_path + "・%02d" % (i // 20)
                for p in ps[i:i+20]:
                    class_map[p] = nl
                leaf_count[nl] = len(ps[i:i+20])
            del leaf_count[leaf_path]
    print("post-split round", _round, "over:", sum(1 for v in leaf_count.values() if v > 20), flush=True)

# ---- 葉 ≥2 束合: 1件葉を同一上位区分（L1/L2）内の共通葉へ寄せる（2..20 件保証） ----
def _recount():
    lc = Counter()
    for cls in class_map.values():
        lc[cls] += 1
    return lc

leaf_count = _recount()
orphans = [p for p, cls in class_map.items() if leaf_count[cls] == 1]
by_parent = defaultdict(list)
for p in orphans:
    parts = class_map[p].split("/")
    by_parent["/".join(parts[:2])].append(p)
merged = 0
leftover = []
for parent, plist in sorted(by_parent.items()):
    ps = sorted(set(plist))
    if len(ps) == 1:
        leftover.append(ps[0])
        continue
    i = 0
    k = 0
    while i < len(ps):
        rem = len(ps) - i
        take = 20 if rem >= 21 else rem  # 21 件余り→20 件にして 1 件は安全弁へ
        nl = "%s/共通%02d" % (parent, k)
        k += 1
        for p in ps[i:i+take]:
            class_map[p] = nl
        i += take
        merged += take
leftover_by = defaultdict(list)
for p in leftover:
    leftover_by[class_map[p].split("/")[0]].append(p)
for parent1, plist in sorted(leftover_by.items()):
    ps = sorted(set(plist))
    i, k = 0, 90
    while i < len(ps):
        rem = len(ps) - i
        take = 20 if rem > 21 else rem
        nl = "%s/共通%02d" % (parent1, k)
        k += 1
        for p in ps[i:i+take]:
            class_map[p] = nl
        i += take
        merged += take
leaf_count = _recount()
# 最終安全弁: 1 件葉は同親→同 L1 順で未满葉（2..19）へ吸収、残りは同士で 2 件対（一意名）を作る
pair_seq = Counter()
for _ in range(4):
    leaf_count = _recount()
    single = [p for p, cls in class_map.items() if leaf_count[cls] == 1]
    if not single:
        break
    for p in single:
        cls0 = class_map[p]
        parent = "/".join(cls0.split("/")[:2])
        l1 = cls0.split("/")[0]
        target = None
        for scope in (parent + "/", l1 + "/"):
            for cls, c in leaf_count.items():
                if cls.startswith(scope) and 2 <= c <= 19:
                    target = cls
                    break
            if target:
                break
        if target:
            class_map[p] = target
            leaf_count[cls0] -= 1
            leaf_count[target] += 1
        elif leaf_count[cls0] == 1:  # まだ孤立なら他孤立と 2 件対
            other = [q for q in single if q != p and class_map[q] != cls0
                     and leaf_count[class_map[q]] == 1]
            if other:
                q0 = other[0]
                cls1 = class_map[q0]
                pair_seq[parent] += 1
                nl = parent + "/共通99-%02d" % pair_seq[parent]
                class_map[p] = nl
                class_map[q0] = nl
                leaf_count[cls0] -= 1
                leaf_count[cls1] -= 1
                leaf_count[nl] += 2
    leaf_count = _recount()
print("leaf>=2 merge:", merged, "min_leaf:", min(leaf_count.values()), flush=True)

# ---- 最終ゲート（来源非依存の双方向収束 2..20）: over20 は 2..20 chunk に再分割、1 件葉は吸収/対作り ----
import math
def _split_over(leaf_path, pages):
    c = len(pages)
    nc = max(2, math.ceil(c / 20))
    size = math.ceil(c / nc)  # 例: 21→11+10、2..20 を保証
    ps = sorted(pages)
    for i in range(0, c, size):
        nl = "%s・%02d" % (leaf_path, i // size + 1)
        for p in ps[i:i + size]:
            class_map[p] = nl

for _round in range(8):
    leaf_count = _recount()
    over = {k: c for k, c in leaf_count.items() if c > 20}
    single = [p for p, cls in class_map.items() if leaf_count[cls] == 1]
    if not over and not single:
        break
    for leaf_path in over:
        _split_over(leaf_path, [p for p, v in class_map.items() if v == leaf_path])
    leaf_count = _recount()
    single = [p for p, cls in class_map.items() if leaf_count[cls] == 1]
    for p in single:
        cls0 = class_map[p]
        l1 = cls0.split("/")[0]
        target = None
        for scope in ("/".join(cls0.split("/")[:2]) + "/", l1 + "/"):
            for cls, c in leaf_count.items():
                if cls.startswith(scope) and 2 <= c <= 19:
                    target = cls
                    break
            if target:
                break
        if target:
            class_map[p] = target
            leaf_count[cls0] -= 1
            leaf_count[target] += 1
        elif leaf_count[cls0] == 1:
            other = [q for q in single if q != p and class_map[q] != cls0
                     and leaf_count[class_map[q]] == 1]
            if other:
                q0 = other[0]
                cls1 = class_map[q0]
                pair_seq[l1] += 1
                nl = l1 + "/最終対%02d" % pair_seq[l1]
                class_map[p] = nl
                class_map[q0] = nl
                leaf_count[cls0] -= 1
                leaf_count[cls1] -= 1
                leaf_count[nl] += 2
    print("final-gate round", _round, "over:", sum(1 for c in leaf_count.values() if c > 20),
          "single:", sum(1 for c in leaf_count.values() if c == 1), flush=True)

over = {k: c for k, c in leaf_count.items() if c > 20}
(OUT / "class_map.json").write_text(json.dumps(class_map, ensure_ascii=False, indent=1), encoding="utf-8")
gate = {"source": "llm_full_read", "total_pages": len(class_map), "leaves": len(leaf_count),
        "over20": len(over), "max_leaf": max(leaf_count.values()),
        "over_detail": dict(sorted(over.items(), key=lambda x: -x[1])[:40])}
(OUT / "leaves.json").write_text(json.dumps(gate, ensure_ascii=False, indent=1), encoding="utf-8")
(OUT / "quality.json").write_text(json.dumps(dict(quality), ensure_ascii=False, indent=1), encoding="utf-8")
print("PAGES:", len(class_map), "LEAVES:", len(leaf_count), "OVER20:", len(over), "MAX:", max(leaf_count.values()))
print("QUALITY:", dict(quality))
