# -*- coding: utf-8 -*-
"""同一篇引用系列の配置一致監査（v24 監査で world 60 件の主因が同一スレ系列の drift と判明）。

pages の refs（units/YJ-xxx 引用）から篇ごとに配置世界の多数決を取り、
篇の多数世界と異なる世界に置くページを drift として列挙する。
AE 面（実世界参照）・メタ面は対象外（規則 A/H2 が既に決定論）。
出力: drift JSON（篇 → 世界分布 → drift ページ）。監査用ゲート、publish には繋がない。
"""
import json, re, sys
from pathlib import Path
from collections import Counter, defaultdict

W = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi")
SM = W / "system_index/system_map.json"
CONTENT = Path("C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
OUT = W / "system_index/thread_consistency.json"
WORLDS = ["キュトス世界", "言語魔術世界", "現代系", "メタ・コミュニティ", "横断・普遍"]

def main():
    sm = json.loads(SM.read_text(encoding="utf-8"))
    unit_re = re.compile(r"units/(YJ-[A-Z]*\d+)")
    page_units = {}
    for page in sm:
        f = CONTENT / (page + ".md")
        if not f.is_file():
            continue
        txt = f.read_text(encoding="utf-8", errors="ignore")
        page_units[page] = set(unit_re.findall(txt))
    unit_world = defaultdict(Counter)
    for page, units in page_units.items():
        parts = sm[page].split("/")
        if len(parts) < 2:
            continue
        world = parts[1]
        if world not in WORLDS:
            continue
        first = parts[0]
        if first.startswith("実世界参照") or first == "メタ・創作活動":
            continue  # 規則 A/H2 管轄
        for u in units:
            unit_world[u][world] += 1
    drift = {}
    for u, c in sorted(unit_world.items()):
        if len(c) < 2:
            continue
        majority, tot = c.most_common(1)[0]
        if sum(c.values()) < 3:
            continue  # 3 件以上の使用篇のみ判定対象
        pages = [p for p, us in page_units.items()
                 if u in us and sm[p].split("/")[1] in WORLDS
                 and not sm[p].split("/")[0].startswith("実世界参照")
                 and sm[p].split("/")[0] != "メタ・創作活動"
                 and sm[p].split("/")[1] != majority]
        if pages:
            drift[u] = {"worlds": dict(c), "majority": majority, "drift_pages": sorted(pages)[:40]}
    OUT.write_text(json.dumps(drift, ensure_ascii=False, indent=1), encoding="utf-8")
    tot_pages = sum(len(v["drift_pages"]) for v in drift.values())
    print("units_with_drift:", len(drift), "drift_pages(sampled):", tot_pages, flush=True)
    for u, v in list(drift.items())[:15]:
        print("UNIT", u, "majority", v["majority"], "worlds", v["worlds"], "n", len(v["drift_pages"]), flush=True)

if __name__ == "__main__":
    main()
