#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""classify_yuragi_system_merge.py — system 軸権威マージ
優先: system_verdicts.json（監査裁定）> system_llm/*.jsonl（LLM 全件実読）> 決定論 system_map.json。
葉ゲート 2..20 収束ループは classify_yuragi_system.py と同一。
出力: system_index/system_map.json（権威版）, system_leaves.json, GATE_CLEAN マーク。
"""
import json, re, sys, math
from pathlib import Path
from collections import Counter, defaultdict

BASE = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi")
OUT = BASE / "system_index"
LLMDIR = BASE / "system_llm"
WORLDS = {"キュトス世界", "言語魔術世界", "現代系", "メタ・コミュニティ", "横断・普遍"}
LAYERS = {"works": "works", "entities": "entities", "allusion": "allusion_entities", "topics": "topics"}

base_file = OUT / "system_map_v1.json"
if not base_file.is_file():
    base_file = OUT / "system_map.json"
base_map = json.loads(base_file.read_text(encoding="utf-8"))
sys_map = dict(base_map)
n_llm = n_verd = 0

# 1) LLM 全件実読台帳（同一ページは後続 run の再裁定で上書き）
for layer, dname in LAYERS.items():
    f = LLMDIR / (layer + ".jsonl")
    if not f.is_file():
        continue
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except Exception:
            continue
        page = rec.get("page")
        dom = rec.get("domain", "")
        if not page or not dom:
            continue
        w = rec.get("world", "")
        if w not in WORLDS:
            w = "横断・普遍"
        grp = rec.get("grp", "").replace("/", "・").strip()
        rel = "%s/%s" % (dname, page)
        if rel not in base_map:
            continue
        sys_map[rel] = "%s/%s/%s" % (dom, w, grp)
        n_llm += 1

# 2) 監査裁定（system_verdicts.json があれば最高優先）
vp = BASE / "system_verdicts.json"
VERDED = set()
if vp.is_file():
    v = json.loads(vp.read_text(encoding="utf-8"))
    for rel, path in v.items():
        # register_v12 以降の dict 形裁定 {"was","now","cause","src"} は now を採用（was は来歴）
        if isinstance(path, dict):
            path = path.get("now", "")
        if not isinstance(path, str) or not path:
            continue
        parts = path.split("/")
        if rel not in sys_map:
            continue
        if len(parts) >= 3:
            sys_map[rel] = "/".join(parts[:3])
            n_verd += 1
        elif len(parts) == 2:
            grp = sys_map[rel].split("/")[2] if len(sys_map[rel].split("/")) >= 3 else "同系99"
            sys_map[rel] = "%s/%s/%s" % (parts[0], parts[1], grp)
            n_verd += 1
        VERDED.add(rel)


# ---- 規則 R1（v17・2026-12-09 v5 監査）: メタ・創作活動ドメインの葉 world はメタ・コミュニティに統一 ----
# 実況・お題・メタ議論の創作は作者コミュニティ活動であり、篇世界（言語魔術/キュトス/現代系）を葉に持たない。
n_rule_r1 = 0
for _p in list(sys_map):
    if _p in VERDED:
        continue
    _parts = sys_map[_p].split("/")
    if len(_parts) < 3:
        continue
    if _parts[0] == "メタ・創作活動" and _parts[1] != "メタ・コミュニティ":
        _parts[1] = "メタ・コミュニティ"
        sys_map[_p] = "/".join(_parts)
        n_rule_r1 += 1
print("R1 meta-domain world normalize:", n_rule_r1, flush=True)

# ---- 監本 500 件全件実読（2026-12-08）による原因層恒久規剉 ----
# 規剉 A: allusion_entities 面は domain に実世界参照・ 接頭必須
AE_MAP = {
    "人物": "実世界参照・歴史・人物",
    "神格・信仰": "実世界参照・神話",
    "魔術・科学の仕組み": "実世界参照・科学",
    "物品・道具": "実世界参照・生活",
    "生活・文化": "実世界参照・生活",
    "种族・生物": "実世界参照・生活",
    "種族・生物": "実世界参照・生活",
    "技・武具": "実世界参照・生活",
    "言語・文字": "実世界参照・文学",
    "物語・文学": "実世界参照・文学",
    "劇中文献": "実世界参照・文学",
    "世界観・宇宙论": "実世界参照・社会",
    "世界観・宇宙論": "実世界参照・社会",
    "組絑・势力": "実世界参照・社会",
    "組織・勢力": "実世界参照・社会",
    "現象・出来事": "実世界参照・社会",
    "概念・思想": "実世界参照・社会",
    "地理・場所": "実世界参照・社会",
}
n_rule_a = 0
for _p in list(sys_map):
    if _p in VERDED:
        continue
    if not _p.startswith("allusion_entities/"):
        continue
    _parts = sys_map[_p].split("/")
    if len(_parts) < 3:
        continue
    if _parts[1] == "キュトス世界":
        _parts[1] = "現代系"
        sys_map[_p] = "/".join(_parts)
        n_rule_a += 1
        _parts = sys_map[_p].split("/")
    if _parts[0].startswith("実世界参照・") or _parts[0] == "メタ・創作活動":
        # v12 規則 A 拡張: AE 面 world は全 world から現代系へ統一（実在参照=現代系）
        if _parts[1] != "現代系":
            _parts[1] = "現代系"
            sys_map[_p] = "/".join(_parts)
            n_rule_a += 1
        continue
    _d = AE_MAP.get(_parts[0])
    if _d:
        _parts[0] = _d
        sys_map[_p] = "/".join(_parts)
        n_rule_a += 1
    if sys_map[_p].split("/")[1] != "現代系":
        _parts = sys_map[_p].split("/")
        _parts[1] = "現代系"
        sys_map[_p] = "/".join(_parts)
        n_rule_a += 1

# 規剉 B: works 面は frontmatter type に律う
CONTENT = Path("C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
TYPE_MAP = {
    "物語": "物語・文学", "韻文": "物語・文学",
    "短編・小説": "物語・文学", "小説": "物語・文学",
    "小説断片": "物語・文学", "小説採録": "物語・文学",
    "短編": "物語・文学", "詩": "物語・文学",
    "脚本": "物語・文学", "落書": "物語・文学",
    "朗读": "物語・文学", "朗読": "物語・文学",
    "唱問": "物語・文学", "歌唱": "物語・文学",
    "劇中作品": "劇中文献", "劇中詩": "劇中文献",
    "劇中歌词": "劇中文献", "劇中歌詞": "劇中文献",
    "劇中书籍": "劇中文献", "劇中書籍": "劇中文献",
    "资料集": "メタ・創作活動", "資料集": "メタ・創作活動",
}
def _tc(t):
    t = t.replace("（", "(").replace("）", ")").strip()
    if t.startswith("劇中作品文"):
        return "劇中文献"
    t = t.split("(")[0].strip()
    d = TYPE_MAP.get(t)
    if d:
        return d
    for seg in t.split("・"):
        d = TYPE_MAP.get(seg.strip())
        if d:
            return d
    return None

# 規則 C（v2 監査 90.8%→ 原因クラス A: 作中創作の world が篇メタ票で drift）:
# works/topics 面は frontmatter type に律い作中創作の内容世界＝キュトス世界。
# 篇がメタ実況であること（form 層）は作中設定の観測であり、内容世界の meta/現代系化は誤り。
# 公開 world: frontmatter があればそれが最優先（世界軸 v4.0 99% 収束台）。
WORK_TYPE_SET = {"設定資料", "物語", "韻文", "伝承・記録", "劇中作品", "世界観", "仕組み",
                 "伝承文", "設定文", "人物", "人物・存在", "組織", "組織・勢力", "場所",
                 "出来事", "生物", "文化", "生活", "物品", "技術", "能力", "神格", "宗教"}
n_rule_b = 0
n_rule_c = 0
for _p in list(sys_map):
    if not (_p.startswith("works/") or _p.startswith("topics/")):
        continue
    if _p in VERDED:
        continue
    f = CONTENT / _p
    if not f.is_file():
        continue
    head = f.read_text(encoding="utf-8")[:1200]
    i0 = head.find("---")
    if i0 < 0:
        continue
    i1 = head.find("---", i0 + 3)
    fm = head[i0 + 3:i1]
    tm = re.search(r"(?<![A-Za-z_])(?:类型|類型|type):\s*['\"]?([^'\"]+)", fm)
    if not tm:
        continue
    # 規則 C: 作中 type のページは内容世界＝キュトス世界（篇メタ票による drift 是正）
    _wm = re.search(r"world:\s*['\"]?([^'\"]+)", fm)
    _wfm = _wm.group(1).strip() if _wm else ""
    if _p.startswith("works/"):
        _t0 = tm.group(1)
    else:
        _t0 = tm.group(1)
    _parts0 = sys_map[_p].split("/")
    # v67: C は篇世界が特定不能（横断・普遍）の page のみキュトス化。
    # 篇世界が特定（現代系/言語魔術/メタ）なら G の篇準拠が世界軸権威として優先（v4 監査 92.6% 裁定）。
    if (len(_parts0) >= 3 and _wfm not in WORLDS
            and any(s in _t0 for s in WORK_TYPE_SET)
            and _parts0[1] == "横断・普遍"):
        _parts0[1] = "キュトス世界"
        sys_map[_p] = "/".join(_parts0)
        n_rule_c += 1
    if not _p.startswith("works/"):
        continue
    _d = _tc(tm.group(1))
    if not _d:
        continue
    _parts = sys_map[_p].split("/")
    if len(_parts) >= 3 and _parts[0] != _d:
        _parts[0] = _d
        sys_map[_p] = "/".join(_parts)
        n_rule_b += 1
print("SYS RULES: AE-prefix", n_rule_a, "type-conform", n_rule_b, "world-conform", n_rule_c, flush=True)

# ---- v3 監査 93.4%→ 恒久規則 D/E/F/G（2026-12-09）----
# 規則 D: entities 面は frontmatter type（主体型）に律う。series 名でなくページ主体。
ENT_TYPE_MAP = {
    "登場人物": "人物", "人物": "人物", "神": "神格・信仰", "神格": "神格・信仰",
    "種族": "種族・生物", "生物": "種族・生物", "動物": "種族・生物",
    "場所": "地理・場所", "地域": "地理・場所",
    "物品": "物品・道具", "武具": "技・武具", "技術": "技・武具", "能力": "技・武具",
    "魔術": "魔術・科学の仕組み", "魔法": "魔術・科学の仕組み",
    "組織": "組織・勢力", "勢力": "組織・勢力", "国家": "組織・勢力",
    "現象": "現象・出来事", "出来事": "現象・出来事", "事件": "現象・出来事",
    "言語": "言語・文字", "文字": "言語・文字", "用語": "言語・文字",
    "書物・文献": "劇中文献", "劇中文献": "劇中文献", "劇中作品": "劇中文献",
    "概念": "概念・思想", "思想": "概念・思想",
    "文化": "生活・文化", "生活": "生活・文化", "風俗": "生活・文化",
}
SPECIES_RE = re.compile(r"人間|人種|種族|神々?|精霊|竜|龍|魔物|妖怪|生物")
# v67: 主体が神格か人物かは frontmatter type 直接写像を優先し、人物系 type のとき title 語彙で神格/職業を判別する。
DIV_RE = re.compile(r"神|神格|女神|神霊|神々|魔神|天使|竜神|祖神|聖神|耀神|大力神|主神")
JOBO_RE = re.compile(r"騎士|王女|王|女王|皇帝|錬金術師|プログラマー|魔法使い|陰陽師|巫女|剣士|武闘家|歌手|作曲家|技術者|監督|画家|作者|職人|商|番長|令嬢|令子|王子|姫|戦士|僧|司祭|神官|工匠|鍛冶")
n_rule_d = 0
for _p in list(sys_map):
    if _p in VERDED:
        continue
    f = CONTENT / _p
    if not f.is_file():
        continue
    fm = f.read_text(encoding="utf-8")[:1200]
    i0 = fm.find("---")
    if i0 < 0:
        continue
    i1 = fm.find("---", i0 + 3)
    fm = fm[i0 + 3:i1]
    tm = re.search(r"(?<![A-Za-z_])(?:类型|類型|type):\s*['\"]?([^'\"]+)", fm)
    if not tm:
        # v67: type 欠落 page は class frontmatter L1 で主体型を補う（305 class の裁定）
        cm = re.search(r"class:\s*['\"]?([^/\"']+)", fm)
        if not cm:
            continue
        _t = cm.group(1).strip()
    else:
        _t = tm.group(1).strip()
    _parts = sys_map[_p].split("/")
    if len(_parts) < 3:
        continue
    _d = None
    if _p.startswith("entities/"):
        _d = ENT_TYPE_MAP.get(_t)
        if _t in ("人物", "登場人物", "人物・存在"):
            # type が人物系のとき title 語彙が主体規定（神格名/職業名）
            if DIV_RE.search(_p) and not re.search(r"猫|犬|竜騎士", _p):
                _d = "神格・信仰"
            elif JOBO_RE.search(_p):
                _d = "人物"
            else:
                _d = "人物"
        elif _d is None:
            _d = "神格・信仰" if DIV_RE.search(_p) else None
    elif _p.startswith("topics/"):
        if _t == "人物・存在":
            _d = "種族・生物" if SPECIES_RE.search(_p) else ("神格・信仰" if DIV_RE.search(_p) else "人物")
        elif _t == "出来事":
            _d = "現象・出来事"
        elif _t in ("企画・活動", "企画", "活動"):
            _d = "メタ・創作活動"
        elif _t in ("世界観",):
            _d = None
        elif _t in ("仕組み",):
            _d = None
    elif _p.startswith("works/") and _t in ("設定資料", "設定文", "物語", "短編", "小説", "伝承", "伝承文"):
        # v67: works 面の主体名紹介ページ（神格設定等）は title 主体に律う。
        # 創世/宇宙論・技/道具が主題のページは主体解決しない（v4 監査 217/382 の class）。
        if (re.search(r"神|魔神|天使|竜神", _p)
                and not re.search(r"創世|神話|宇宙|必殺技|大魔法|魔法|宝剣|剣|砲|道具|アイテム|武具|拳|斬り", _p)):
            _d = "神格・信仰"
    if _d and _parts[0] != _d:
        _parts[0] = _d
        sys_map[_p] = "/".join(_parts)
        n_rule_d += 1

# 規則 E: AE 面は frontmatter 分類 type に律い実世界参照接頭を直接付与。
AE_TYPE_MAP = {
    "文学": "実世界参照・文学", "神話・宗教": "実世界参照・神話",
    "ブランド・商品": "実世界参照・ブランド", "ブランド": "実世界参照・ブランド",
    "歴史・人物": "実世界参照・歴史・人物", "人物": "実世界参照・歴史・人物",
    "科学・技術": "実世界参照・科学", "科学": "実世界参照・科学",
    "地理": "実世界参照・地理", "生活": "実世界参照・生活",
    "社会・制度": "実世界参照・社会", "ゲーム・遊戯": "実世界参照・ゲーム",
    "芸能": "実世界参照・芸能",
}
n_rule_e = 0
for _p in list(sys_map):
    if not _p.startswith("allusion_entities/") or _p in VERDED:
        continue
    f = CONTENT / _p
    if not f.is_file():
        continue
    fm = f.read_text(encoding="utf-8")[:1200]
    i0 = fm.find("---")
    if i0 < 0:
        continue
    i1 = fm.find("---", i0 + 3)
    fm = fm[i0 + 3:i1]
    tm = re.search(r"(?<![A-Za-z_])(?:类型|類型|type):\s*['\"]?([^'\"]+)", fm)
    if not tm:
        continue
    _d = AE_TYPE_MAP.get(tm.group(1).strip())
    if not _d:
        continue
    _parts = sys_map[_p].split("/")
    if len(_parts) >= 3 and _parts[0] != _d:
        _parts[0] = _d
        sys_map[_p] = "/".join(_parts)
        n_rule_e += 1

# 規則 F: works/topics 面は AE 専用接頭を使わない → メタ・創作活動へ。
n_rule_f = 0
for _p in list(sys_map):
    if _p in VERDED:
        continue
    if not (_p.startswith("works/") or _p.startswith("topics/")):
        continue
    _parts = sys_map[_p].split("/")
    if len(_parts) >= 3 and _parts[0].startswith("実世界参照・"):
        _parts[0] = "メタ・創作活動"
        sys_map[_p] = "/".join(_parts)
        n_rule_f += 1

# 規則 G: works/topics 面は出典篇の世界が現代系/言語魔術世界の特定世界なら内容世界もそれに従う
#（きゆら series 等、篇世界が内容世界を規定する）。public world: frontmatter が最優先。
import importlib.util as _iu
_spec = _iu.spec_from_file_location("ywm", "C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/scripts/yuragi_worldmap.py")
_ywm = _iu.module_from_spec(_spec)
_spec.loader.exec_module(_ywm)
UNIT_WORLD = {u: t[0] for u, t in _ywm.UNIT_MAP.items()}
n_rule_g = 0
for _p in list(sys_map):
    if _p in VERDED:
        continue
    if not (_p.startswith("works/") or _p.startswith("topics/") or _p.startswith("entities/")):
        continue
    f = CONTENT / _p
    if not f.is_file():
        continue
    body = f.read_text(encoding="utf-8")
    if re.search(r"world:\s*['\"]?(?:キュトス世界|言語魔術世界|現代系|メタ・コミュニティ|横断・普遍)", body[:1500]):
        continue
    _parts = sys_map[_p].split("/")
    if len(_parts) < 3 or _parts[1] not in ("キュトス世界", "メタ・コミュニティ", "横断・普遍"):
        continue
    votes = Counter(UNIT_WORLD.get(u) for u in re.findall(r"YJ-[TM]\d+", body) if u in UNIT_WORLD)
    votes = Counter({k: c for k, c in votes.items() if k in ("現代系", "言語魔術世界", "メタ・コミュニティ")})
    if not votes:
        continue
    top, tc = votes.most_common(1)[0]
    tot = sum(votes.values())
    if tc >= max(2, tot):
        _parts[1] = top
        sys_map[_p] = "/".join(_parts)
        n_rule_g += 1

# 規則 G2（v5 監査 83.6%→ 世界軸 drift 44件）: 作中主体ページの主要篇準則。
# 最多参照（>=2件）の篇の世界へ L2 を一致させる。篇横断の混合票で本文世界と無関係な世界へ流れるのを防ぐ。
# AE 面・メタ・創作活動面は対象外。public world: frontmatter は規則 I で処理済み（ここでは対象篇に frontmatter 世界がある page を素通りさせない）。
n_rule_g2 = 0
for _p in list(sys_map):
    if _p in VERDED:
        continue
    if not (_p.startswith("works/") or _p.startswith("topics/") or _p.startswith("entities/")):
        continue
    _parts = sys_map[_p].split("/")
    if len(_parts) < 3:
        continue
    if _parts[0].startswith("実世界参照・") or _parts[0] == "メタ・創作活動":
        continue
    if _parts[1] == "横断・普遍":
        continue
    f = CONTENT / _p
    if not f.is_file():
        continue
    us = Counter(re.findall(r"YJ-[TM]\d+", f.read_text(encoding="utf-8")))
    if not us:
        continue
    top_u, tc = us.most_common(1)[0]
    if tc < 2:
        continue
    w = UNIT_WORLD.get(top_u)
    if w and w != _parts[1]:
        _parts[1] = w
        sys_map[_p] = "/".join(_parts)
        n_rule_g2 += 1

# 規則 G3（v25 監査 17.8%→ 世界軸 drift 主因）: 引用 1 件でも篇世界の多数（共有率>=60%）へ L2 を一致させる。
# G/G2 の閾値 max(2,tot) に落ちる単一引用ページ（v25 で 304/313/345/416/422/446/449 型 13+件）の恒久対策。
# 内属 override: 主体名が非メタ篇に出現してその世界が多数なら篇引用より内属世界を優先する（ヴァンパイア→キュトス型）。
# AE 面・メタ・創作活動面・frontmatter world 付きページは対象外（規則 I 権威が先）。
n_rule_g3 = 0
_g3_cand = []
for _p in list(sys_map):
    if _p in VERDED:
        continue
    if not (_p.startswith("works/") or _p.startswith("topics/") or _p.startswith("entities/")):
        continue
    _parts = sys_map[_p].split("/")
    if len(_parts) < 3:
        continue
    if _parts[0].startswith("実世界参照・") or _parts[0] == "メタ・創作活動":
        continue
    if _parts[1] == "横断・普遍":
        continue
    f = CONTENT / _p
    if not f.is_file():
        continue
    _body = f.read_text(encoding="utf-8")
    if re.search(r"world:\s*['\"]?(?:キュトス世界|言語魔術世界|現代系|メタ・コミュニティ|横断・普遍)", _body[:1500]):
        continue
    votes = Counter(UNIT_WORLD.get(u) for u in set(re.findall(r"YJ-[TM]\d+", _body))
                    if UNIT_WORLD.get(u) in ("キュトス世界", "言語魔術世界", "現代系", "メタ・コミュニティ"))
    if not votes:
        continue
    top, tc = votes.most_common(1)[0]
    if tc * 5 < sum(votes.values()) * 3:
        continue
    if top == _parts[1]:
        continue
    stem = _p.split("/", 1)[1].rsplit(".", 1)[0]
    names = {n for n in (stem, stem.replace("_", "・"), stem.replace("_", "/")) if len(n) >= 3}
    if not names:
        names = {stem}
    _g3_cand.append((_p, top, names))
_name_world = defaultdict(Counter)
if _g3_cand:
    _all_names = set()
    for _, _, ns in _g3_cand:
        _all_names |= ns
    _ordered = sorted(_all_names, key=len, reverse=True)
    _pat = [re.compile("|".join(re.escape(n) for n in _ordered[i:i + 80])) for i in range(0, len(_ordered), 80)]
    for u, w in UNIT_WORLD.items():
        if w not in ("キュトス世界", "言語魔術世界", "現代系"):
            continue
        uf = CONTENT / "units" / (u + ".md")
        if not uf.is_file():
            continue
        utxt = uf.read_text(encoding="utf-8", errors="ignore")
        for _rx in _pat:
            for mm in _rx.findall(utxt):
                _name_world[mm][w] += 1
for _p, _top, _names in _g3_cand:
    _nw = Counter()
    for n in _names:
        _nw += _name_world.get(n, Counter())
    if _nw:
        _wtop, _wc = _nw.most_common(1)[0]
        if _wc * 5 >= sum(_nw.values()) * 3:
            _top = _wtop
    _parts = sys_map[_p].split("/")
    if _parts[1] != _top:
        _parts[1] = _top
        sys_map[_p] = "/".join(_parts)
        n_rule_g3 += 1
print("SYS RULES: g3-main-unit-world", n_rule_g3, flush=True)

# 規則 I（v4 監査 92.6%→ 018/158 class）: 公開 world: frontmatter（世界軸 v4.0 99% 台帳）への能動準則。
# system 軸の L2 は frontmatter world と一致しなければならない（設計方針「frontmatter 最優先」の能動実装）。
n_rule_i = 0
for _p in list(sys_map):
    if not (_p.startswith("works/") or _p.startswith("topics/") or _p.startswith("entities/")):
        continue
    if _p in VERDED:
        continue
    f = CONTENT / _p
    if not f.is_file():
        continue
    body = f.read_text(encoding="utf-8")[:1500]
    wm = re.search(r"world:\s*['\"]?(キュトス世界|言語魔術世界|現代系|メタ・コミュニティ|横断・普遍)", body)
    if not wm:
        continue
    _parts = sys_map[_p].split("/")
    if len(_parts) >= 3 and _parts[1] != wm.group(1):
        _parts[1] = wm.group(1)
        sys_map[_p] = "/".join(_parts)
        n_rule_i += 1

# 規則 H1b（v4 監査 92.6%→ 4类）: メタ・コミュニティ篇の物語・劇中文献 = 現実コミュニティの創作活動
#（実況スレの即興朗読・劇・ゲーム実況は作品内容でなく実活動）。篇世界が現代系（きゆら/ゆらぎ学園）は内容世界を維持。
n_rule_h1b = 0
for _p in list(sys_map):
    if _p in VERDED:
        continue
    if not (_p.startswith("works/") or _p.startswith("topics/")):
        continue
    _parts = sys_map[_p].split("/")
    if len(_parts) >= 3 and _parts[1] == "メタ・コミュニティ" and _parts[0] in ("物語・文学", "劇中文献"):
        _parts[0] = "メタ・創作活動"
        sys_map[_p] = "/".join(_parts)
        n_rule_h1b += 1

# 規則 H1c: 無題系 = 実在作者の実況劇（実世界の創作活動）
n_rule_h1c = 0
for _p in list(sys_map):
    if _p in VERDED:
        continue
    if not _p.startswith("works/"):
        continue
    _title = _p[len("works/"):].rsplit(".", 1)[0]
    if _title.startswith("無題"):
        _parts = sys_map[_p].split("/")
        if len(_parts) >= 3 and _parts[0] != "メタ・創作活動":
            _parts[0] = "メタ・創作活動"
            sys_map[_p] = "/".join(_parts)
            n_rule_h1c += 1

# 規則 H2（044类→v5 265/319/432/471/488 class に拡張）: メタ・創作活動は現実コミュニティの活動
# → world はメタ・コミュニティ（篇世界が言語魔術/キュトス/横断でも実活動はメタ世界）。
# ただし主要篇が現代系（ゆらぎ学園/ゆらぎ市/きゆら系の実活動篇）の page は内容世界（現代系）を維持する。
n_rule_h2 = 0
for _p in list(sys_map):
    if _p in VERDED:
        continue
    _parts = sys_map[_p].split("/")
    if len(_parts) < 3 or _parts[0] != "メタ・創作活動" or _parts[1] == "メタ・コミュニティ":
        continue
    w_main = ""
    f = CONTENT / _p
    if f.is_file():
        us = Counter(re.findall(r"YJ-[TM]\d+", f.read_text(encoding="utf-8")))
        if us:
            w_main = UNIT_WORLD.get(us.most_common(1)[0][0], "")
    if w_main == "現代系":
        continue
    _parts[1] = "メタ・コミュニティ"
    sys_map[_p] = "/".join(_parts)
    n_rule_h2 += 1

# 規則 K（v5 監査 C class）: 組織語彙の主体解決。topics/works 面の作中タイトルが
# 教団・騎士団・連合・共和国・国家群・聖社で終わる page は組織・勢力へ（人物/種族 drift 防止）。
n_rule_k = 0
for _p in list(sys_map):
    if _p in VERDED:
        continue
    if not (_p.startswith("topics/") or _p.startswith("works/")):
        continue
    _title = _p.split("/", 1)[1].rsplit(".", 1)[0]
    if not re.search(r"(教団|騎士団|連合|共和国|国家群|聖社)$", _title):
        continue
    _parts = sys_map[_p].split("/")
    if len(_parts) >= 3 and _parts[0] in ("人物", "種族・生物") and _parts[1] == "キュトス世界":
        _parts[0] = "組織・勢力"
        sys_map[_p] = "/".join(_parts)
        n_rule_k += 1
print("SYS RULES2: subject", n_rule_d, "ae-type", n_rule_e, "prefix", n_rule_f, "unit-world", n_rule_g,
      "main-unit-world", n_rule_g2, "frontmatter-world", n_rule_i, "meta-creation-conform", n_rule_h1b, n_rule_h1c, n_rule_h2,
      "org-lex", n_rule_k, flush=True)

# 規則 D2（v25 監査 major type 11件の恒久化）: タイトル語彙による主体解決。
# 神群→神格・信仰／組織語（教団…師団・委員会・劇団・結社・帝国・王国）→組織・勢力／
# 武器語（槍・剣・刀・弓）で世界観・概念・現象に付いているもの→技・武具／魔術・加工→魔術・科学の仕組み。
n_rule_d2 = 0
for _p in list(sys_map):
    if _p in VERDED:
        continue
    if _p.startswith("allusion_entities/"):
        continue
    _title = _p.split("/", 1)[1].rsplit(".", 1)[0]
    _parts = sys_map[_p].split("/")
    if len(_parts) < 3:
        continue
    _l1 = _parts[0]
    if _l1 in ("メタ・創作活動",):
        continue
    _new = None
    if re.search(r"神群$", _title) and _l1 != "神格・信仰":
        _new = "神格・信仰"
    elif re.search(r"(教団|騎士団|連合|共和国|国家群|聖社|師団|委員会|劇団|結社|帝国|王国)$", _title) \
            and _l1 in ("人物", "種族・生物", "神格・信仰"):
        _new = "組織・勢力"
    elif re.search(r"(槍|剣|刀|弓)$", _title) and _l1 in ("世界観・宇宙論", "概念・思想", "現象・出来事"):
        _new = "技・武具"
    elif re.search(r"(魔術|加工)$", _title) and _l1 in ("神格・信仰", "技・武具"):
        _new = "魔術・科学の仕組み"
    if _new and _new != _l1:
        _parts[0] = _new
        sys_map[_p] = "/".join(_parts)
        n_rule_d2 += 1

# ---- v25 パス正規化: L1 エイリアス統一 + 4 段（グループ/葉の入れ子）パスを L1/L2/葉 へ畳む ----
_L1_ALIAS = {"宇宙論・創世": "世界観・宇宙論", "メタ&創作活動": "メタ・創作活動",
             "劇中作品文": "劇中文献", "実世界参照・歴史人物": "実世界参照・歴史・人物"}
n_pathfix = 0
for _p in list(sys_map):
    _parts = sys_map[_p].split("/")
    _o = sys_map[_p]
    if _parts[0] in _L1_ALIAS:
        _parts[0] = _L1_ALIAS[_parts[0]]
    if len(_parts) > 3:
        _parts = [_parts[0], _parts[1]] + _parts[-1:]
    _n = "/".join(_parts)
    if _n != _o:
        sys_map[_p] = _n
        n_pathfix += 1
print("SYS PATHFIX:", n_pathfix, "d2-lex", n_rule_d2, flush=True)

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

# 規則 L（v26 監査 2026-12-11: メタ・コミュニティ世界 drift 52件の恒久対策）:
# G/G2 の篇票でメタ・コミュニティへ流れたページのうち、title が作中实体台帳（entities 面 term: 語彙）と
# 完全一致する作中固有名義は、台帳側の世界（キュトス/言語魔術）へ準拠する。メタ・創作活動と実世界参照系は対象外。
import unicodedata as _ud
def _normL(s):
    return _ud.normalize("NFKC", (s or "")).replace(" ", "").replace("\u3000", "").replace("_", "").lower()
_mterms = {}
_sitec = Path("C:/Users/d5dx/Downloads/Code/YuragiWiki/content/entities")
if _sitec.is_dir():
    for _f in _sitec.rglob("*.md"):
        _txt = _f.read_text(encoding="utf-8", errors="ignore")
        _mt = re.search(r"^term:\s*(.+)$", _txt, re.M)
        if not _mt:
            continue
        _t = _normL(_mt.group(1).strip().strip("'\""))
        if _t:
            _mterms.setdefault(_t, _f.stem)
n_ruleL = 0
for _p in list(sys_map):
    if _p in VERDED:
        continue
    if not _p.startswith(("works/", "topics/", "entities/")):
        continue
    _parts = sys_map[_p].split("/")
    if len(_parts) != 3 or _parts[1] != "メタ・コミュニティ":
        continue
    if _parts[0] == "メタ・創作活動" or _parts[0].startswith("実世界参照"):
        continue
    _stem = _normL(_p.rsplit("/", 1)[-1][:-3])
    _te = _mterms.get(_stem)
    if not _te:
        continue
    _tw = sys_map.get("entities/" + _te + ".md", "")
    _twl = _tw.split("/")[1] if _tw.count("/") >= 2 else ""
    if _twl not in ("キュトス世界", "言語魔術世界"):
        continue
    sys_map[_p] = _parts[0] + "/" + _twl + "/" + _parts[2]
    n_ruleL += 1
print("rule-L intra-term world override:", n_ruleL, "(terms lexicon:", len(_mterms), ")", flush=True)

pair_seq = Counter()
for _round in range(8):
    leaf_count = _recount()
    over = {k: c for k, c in leaf_count.items() if c > 20}
    if not over:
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
# v87 恒久: 連番葉名 → 主体系名（leaf_clusters/seq_rename.json 権威写替）。
# verdict/LLM 台帳は旧連番名を供給しうるため、書出し直前に写替し公開面の連番を 0 に保つ。
try:
    RN = json.loads((OUT / "leaf_clusters" / "seq_rename.json").read_text(encoding="utf-8"))
except Exception:
    RN = {}
if RN:
    n_rn = 0
    for _p, _leaf in list(sys_map.items()):
        if _leaf in RN:
            sys_map[_p] = RN[_leaf]
            n_rn += 1
    leaf_count = Counter(sys_map.values())
    print("SEQ_RENAME_APPLIED", n_rn, flush=True)
mn, mx = min(leaf_count.values()), max(leaf_count.values())
(OUT / "system_map.json").write_text(json.dumps(sys_map, ensure_ascii=False, indent=1), encoding="utf-8")
gate = {"total_pages": len(sys_map), "leaves": len(leaf_count),
        "min_leaf": mn, "max_leaf": mx, "llm_applied": n_llm, "verdicts_applied": n_verd}
(OUT / "system_leaves.json").write_text(json.dumps(gate, ensure_ascii=False, indent=1), encoding="utf-8")
dom_counts = Counter(v.split("/")[0] for v in sys_map.values())
print("SYS PAGES:", len(sys_map), "LEAVES:", len(leaf_count), "MIN:", mn, "MAX:", mx,
      "LLM:", n_llm, "VERD:", n_verd, flush=True)
assert mn >= 2 and mx <= 20, "LEAF GATE FAIL min=%s max=%s" % (mn, mx)
print("GATE_CLEAN", flush=True)
