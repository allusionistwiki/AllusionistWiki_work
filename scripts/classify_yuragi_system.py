#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""classify_yuragi_system.py — スレッド非依存の「ゆらぎの神話体系」分類軸 system:
  L1 = 神話ドメイン（内容の存在カテゴリ・掲載場所非依存）
  L2 = 世界（5 世界・world frontmatter / 主体実体の world から）
  L3 = 主体グループ（語彙系譜・2..20 葉ゲート）
入力: class_map（LLM 全件実読裁定済み）+ fine_llm 台帳 + world: frontmatter。
出力: system_index/system_map.json, system_leaves.json
"""
import json, re, sys, math
from pathlib import Path
from collections import Counter, defaultdict

CONTENT = Path("C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
BASE = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi")
OUT = BASE / "system_index"
FINEMAP = BASE / "fine_index"

WORLDS = {"キュトス世界", "言語魔術世界", "現代系", "メタ・コミュニティ", "横断・普遍"}

def fm_get(k, s):
    m = re.search(r'^%s: "?([^"\n]+)' % k, s, re.M)
    return m.group(1).strip() if m else ""

def norm(t):
    t = re.sub(r'[〔\[（(].*?[〕\]）)]', '', t)
    return re.sub(r'\s+', '', t).lower()

# ---- 入力台帳 ----
fine_map = json.loads((FINEMAP / "class_map.json").read_text(encoding="utf-8"))
sys_map, leaf_count = {}, Counter()

# LLM 全件実読台帳（system 軸）・監査裁定（最高権威）
sys_llm = {}
for f in (BASE / "system_llm").glob("*.jsonl"):
    for ln in f.read_text(encoding="utf-8").splitlines():
        try:
            rec = json.loads(ln)
            sys_llm[rec["page"]] = rec  # 後読み優先（新しめラウンドが上書き）
        except Exception:
            pass
sys_verdicts = {}
_sv = BASE / "system_verdicts.json"  # 権威台帳（merge と同一。system_index 側は旧路径）
if _sv.is_file():
    sys_verdicts = json.loads(_sv.read_text(encoding="utf-8"))

# 実体 title -> (type, world)
ent_meta = {}
for f in (CONTENT / "entities").glob("*.md"):
    s = f.read_text(encoding="utf-8", errors="ignore")[:600]
    t = fm_get("title", s)
    if not t:
        continue
    ent_meta[norm(t)] = {"type": fm_get("type", s), "world": fm_get("world", s)}
    for a in re.split(r'[,、]', fm_get("aliases", s)):
        a = a.strip()
        if a and norm(a) not in ent_meta:
            ent_meta[norm(a)] = ent_meta[norm(t)]

DOMAIN_BY_TYPE = {
    "人物": "人物", "人物/種族・生物": "人物", "種族・生物": "種族・生物",
    "場所": "地理・場所", "物品": "物品・道具", "技・能力・方法": "技・武具",
    "組織・勢力": "組織・勢力", "概念・思想": "概念・思想",
    "現象・出来事": "現象・出来事", "作中実体": "現象・出来事",
    "作中作品": "劇中文献", "メタ・外界": "メタ・創作活動",
    "作品・メタ": "メタ・創作活動", "言語": "言語・文字",
    # works
    "物語": "物語・文学", "韻文": "物語・文学", "脚本": "物語・文学",
    "劇中作品文": "劇中文献", "メタ・討論": "メタ・創作活動", "作品": "物語・文学",
    "設定資料": "世界観・宇宙論",  # 主体実体がある場合はそのドメインへ解決（下記）
    # topics
    "世界観": "世界観・宇宙論", "仕組み": "魔術・科学の仕組み",
    "出来事": "現象・出来事", "企画・活動": "メタ・創作活動",
    "人物・存在": "人物",
    # allusion
    "神話・宗教": "実世界参照・神話", "文学": "実世界参照・文学",
    "地理": "実世界参照・地理", "歴史・人物": "実世界参照・歴史人物",
    "生活": "実世界参照・生活", "科学・技術": "実世界参照・科学",
    "ブランド・商品": "実世界参照・ブランド", "芸能": "実世界参照・芸能",
    "ゲーム・遊戯": "実世界参照・ゲーム", "社会・制度": "実世界参照・社会",
}

def domain_of(entity_type: str, fallback: str) -> str:
    for seg in reversed([s for s in entity_type.split("/") if s]):
        if seg in DOMAIN_BY_TYPE:
            return DOMAIN_BY_TYPE[seg]
    return fallback

def add_sys(rel, d1, d2, d3):
    d3 = d3.replace("/", "・").strip()
    sys_map[rel] = "%s/%s/%s" % (d1, d2, d3)
    leaf_count[sys_map[rel]] += 1

def resolve_subject_world(subject: str):
    meta = ent_meta.get(norm(subject))
    if meta:
        return meta["type"], meta["world"]
    for k, m in ent_meta.items():
        if len(k) >= 3 and (k in norm(subject) or norm(subject) in k):
            return m["type"], m["world"]
    # 世界軸台帳（監査裁定 term→world、v3.9 99.0% ゲート収束済み）
    for k, w in term_world.items():
        if len(k) >= 2 and (k in norm(subject) or norm(subject) in k):
            return "", w
    return "", ""

# 世界軸台帳: audit_verdicts（最高権威）→ published entity world frontmatter
term_world = {}
_av_path = BASE / "audit_verdicts.json"
if _av_path.is_file():
    for t, w in json.loads(_av_path.read_text(encoding="utf-8")).items():
        if w in WORLDS:
            term_world[norm(t)] = w
for m in ent_meta.values():
    t = m.get("title", "")
    w = m.get("world", "")
    if t and w in WORLDS and norm(t) not in term_world:
        term_world[norm(t)] = w

# 世界軸: L0 単位マップ（185 単元・v3.9 99.0% 収束済みの根拠台帳）
sys.path.insert(0, str(Path(__file__).resolve().parent))
import yuragi_worldmap as ym
UNIT_WORLD = {u: w for u, (w, _d) in ym.UNIT_MAP.items()}

def units_world(full_text: str) -> str:
    ids = sorted(set(re.findall(r'YJ-[TM]\d+', full_text)))
    votes = Counter(UNIT_WORLD[i] for i in ids if i in UNIT_WORLD)
    if not votes:
        return ""
    top, c1 = votes.most_common(1)[0]
    c2 = votes.most_common(2)[1][1] if len(votes) > 1 else 0
    return top if c1 >= max(2, 2 * c2) else top  # 多数決（同数上位は多数側を採用）

# ---- 各層: 主体（class 3層目の subject/対象）から世界観ドメイン解決 ----
def leaf_subject(classpath: str) -> str:
    parts = classpath.split("/")
    return parts[-1] if len(parts) >= 3 else ""

for rel, cls in sorted(fine_map.items()):
    layer, fname = rel.split("/", 1)
    page = CONTENT / layer / fname
    if not page.is_file():
        continue
    s = page.read_text(encoding="utf-8", errors="ignore")
    s600 = s[:600]
    ptype = fm_get("type", s600)
    pworld = fm_get("world", s600)
    if layer in ("entities", "topics"):
        # 実体/話題ページ: 主体＝ページ自その（title/type）。series 名で解決しない。
        subject = fm_get("title", s600) or page.stem
        etype, eworld = (ptype, "")
        _meta = ent_meta.get(norm(subject))
        if _meta and _meta["type"]:
            etype = _meta["type"] if len(_meta["type"]) > len(ptype) else ptype
    else:
        subject = leaf_subject(cls)
        etype, eworld = resolve_subject_world(subject)
        if not subject:
            subject = fm_get("title", s600) or page.stem
    # ドメイン: ページ type（type 軸写像）→ 主体実体 type → 既定
    dom = domain_of(etype, "") if etype else ""
    if not dom:
        dom = domain_of(ptype, "世界観・宇宙論")
    # 世界: ページ world > 主体 world > L0 単位票 > 横断（cross/meta は単位票で上書き）
    w = pworld if pworld in WORLDS else (eworld if eworld in WORLDS else "")
    if w in ("横断・普遍", "メタ・コミュニティ", ""):
        uw = units_world(s)
        if uw:
            w = uw
    if not w:
        w = "横断・普遍"
    # 主体グループ名: 語彙系譜（主体名そのまま。1 件はテーマ単位で束合を後処理に委ねる）
    grp = subject
    # --- LLM 全件実読裁定 / 監査裁定 があれば優先 ---
    _lv = sys_verdicts.get(rel) or sys_llm.get(fname)
    if isinstance(_lv, str):  # 権威台帳は "major/world/leaf" 文字列値
        _p = _lv.split("/")
        _lv = {"domain": _p[0], "world": _p[1], "grp": "/".join(_p[2:])}
    if _lv:
        dom = _lv.get("domain", dom)
        w = _lv.get("world", w)
        grp = _lv.get("grp", "") or grp
    add_sys(rel, dom, w, grp)

# ---- 葉ゲート 2..20（fine と同一の収束ロジック） ----
def _recount():
    lc = Counter()
    for v in sys_map.values():
        lc[v] += 1
    return lc

leaf_count = _recount()

def _split_over(leaf_path, pages):
    c = len(pages)
    nc = max(2, math.ceil(c / 20))
    size = math.ceil(c / nc)
    ps = sorted(pages)
    for i in range(0, c, size):
        nl = "%s・%02d" % (leaf_path, i // size + 1)
        for p in ps[i:i + size]:
            sys_map[p] = nl

pair_seq = Counter()
for _round in range(8):
    leaf_count = _recount()
    over = {k: c for k, c in leaf_count.items() if c > 20}
    if not over:
        # 1 件葉: 同一上位（L1/L2）内で束合 → 同 L1 吸収 → 対作り
        singles = [p for p, v in sys_map.items() if leaf_count[v] == 1]
        if not singles:
            break
        by_parent = defaultdict(list)
        for p in singles:
            by_parent["/".join(sys_map[p].split("/")[:2])].append(p)
        for parent, plist in sorted(by_parent.items()):
            ps = sorted(set(plist))
            i, k = 0, 90
            while i < len(ps):
                rem = len(ps) - i
                take = 20 if rem >= 21 else rem
                if take == 1:
                    break
                nl = "%s/同系%02d" % (parent, k)
                k += 1
                for p in ps[i:i + take]:
                    sys_map[p] = nl
                i += take
        leaf_count = _recount()
        for p in [q for q, v in sys_map.items() if leaf_count[v] == 1]:
            cls0 = sys_map[p]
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
                sys_map[p] = target
                leaf_count[cls0] -= 1
                leaf_count[target] += 1
            elif leaf_count[cls0] == 1:
                other = [q for q in sys_map if q != p and sys_map[q] != cls0
                         and leaf_count[sys_map[q]] == 1]
                if other:
                    q0 = other[0]
                    cls1 = sys_map[q0]
                    pair_seq[l1] += 1
                    nl = l1 + "/同系対%02d" % pair_seq[l1]
                    sys_map[p] = nl
                    sys_map[q0] = nl
                    leaf_count[cls0] -= 1
                    leaf_count[cls1] -= 1
                    leaf_count[nl] += 2
    else:
        for leaf_path in over:
            _split_over(leaf_path, [p for p, v in sys_map.items() if v == leaf_path])
    print("sys-gate round", _round, "over:", sum(1 for c in leaf_count.values() if c > 20),
          "single:", sum(1 for c in leaf_count.values() if c == 1), flush=True)

leaf_count = _recount()
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "system_map.json").write_text(json.dumps(sys_map, ensure_ascii=False, indent=1), encoding="utf-8")
gate = {"total_pages": len(sys_map), "leaves": len(leaf_count),
        "min_leaf": min(leaf_count.values()), "max_leaf": max(leaf_count.values())}
(OUT / "system_leaves.json").write_text(json.dumps(gate, ensure_ascii=False, indent=1), encoding="utf-8")
dom_counts = Counter(v.split("/")[0] for v in sys_map.values())
world_counts = Counter(v.split("/")[1] for v in sys_map.values())
print("SYS PAGES:", len(sys_map), "LEAVES:", len(leaf_count),
      "MIN:", min(leaf_count.values()), "MAX:", max(leaf_count.values()))
print("DOMAINS:", dict(dom_counts))
print("WORLDS:", dict(world_counts))
