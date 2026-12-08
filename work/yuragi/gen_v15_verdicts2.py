# -*- coding: utf-8 -*-
# v15 裁定ファイル最終生成: sheet 3-5 の見出しと system 行を逐語抽出し、
# 全件実読裁定（フィールド変換）を適用して system_verdicts_v15.json を確定する。
import json, io, re, sys

BASE = "C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi"

# ID -> 変換（world=..., domain=..., meta=True は domain→メタ・創作活動 & world→メタ・コミュニティ）
T = {
 206: {"world": "キュトス世界"},
 207: {"domain": "神格・信仰"},
 212: {"world": "キュトス世界"},
 217: {"world": "キュトス世界"},
 227: {"domain": "技・武具"},
 237: {"meta": True},
 239: {"meta": True},
 241: {"meta": True},
 249: {"world": "現代系"},
 264: {"domain": "物語・文学"},
 267: {"meta": True},
 275: {"world": "キュトス世界"},
 281: {"world": "キュトス世界"},
 282: {"world": "キュトス世界"},
 285: {"world": "キュトス世界", "domain": "生活・文化"},
 291: {"world": "キュトス世界"},
 321: {"meta": True},
 328: {"world": "キュトス世界"},
 329: {"meta": True},
 348: {"world": "現代系"},
 354: {"meta": True},
 363: {"meta": True},
 368: {"meta": True},
 369: {"meta": True},
 374: {"world": "現代系"},
 376: {"meta": True},
 382: {"world": "キュトス世界"},
 394: {"world": "キュトス世界"},
 413: {"world": "キュトス世界"},
 415: {"meta": True},
 417: {"meta": True},
 422: {"meta": True},
 423: {"meta": True},
 438: {"meta": True},
 439: {"domain": "生活・文化"},
 450: {"meta": True},
 462: {"meta": True},
 468: {"world": "キュトス世界"},
 470: {"meta": True},
 474: {"world": "キュトス世界"},
}

HEAD = re.compile(r"^## (\d+) (\S+\.md) \| type=")
SYS = re.compile(r"^system: (.+)$")

out = {}
for sh in (3, 4, 5):
    text = io.open(f"{BASE}/system_index/audit_sheet_v15_{sh}.md", encoding="utf-8").read().splitlines()
    cur_id, cur_page, cur_sys = None, None, None
    for line in text:
        h = HEAD.match(line)
        if h:
            cur_id, cur_page = int(h.group(1)), h.group(2)
            cur_sys = None
            continue
        s = SYS.match(line)
        if s and cur_id is not None and cur_page is not None:
            if cur_id in T:
                parts = s.group(1).split("/")
                dom, world, leaf = parts[0], parts[1], "/".join(parts[2:])
                tr = T[cur_id]
                if tr.get("meta"):
                    dom, world = "メタ・創作活動", "メタ・コミュニティ"
                if "domain" in tr: dom = tr["domain"]
                if "world" in tr: world = tr["world"]
                out[cur_page] = f"{dom}/{world}/{leaf}"
            cur_id = None

# sheet1-2 分の検証済み裁定を合成
prev = json.load(io.open(f"{BASE}/system_verdicts_v15.json", encoding="utf-8"))
merged = {k: v for k, v in prev.items() if k not in out}
merged.update(out)

# 全 key を system_map と照合
m = json.load(io.open(f"{BASE}/system_index/system_map.json", encoding="utf-8"))
miss = [k for k in merged if k not in m]
print("total", len(merged), "missing", len(miss))
for k in miss: print("MISS:", k)
if miss:
    sys.exit(1)

json.dump(merged, io.open(f"{BASE}/system_verdicts_v15.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("WROTE", len(merged))
