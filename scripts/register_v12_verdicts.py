# -*- coding: utf-8 -*-
"""v12: 監査 lane の fix 経路をそのまま裁定登録する（検証ゲート付き）。

audit_v12_read_*.json（id/verdict/cause/fix）+ audit_sheet_v12_*.md の id→page 対応から、
major 行の page → fix 経路を system_verdicts.json と v12_verdict_reg.json へ登録。
検証: 3 段、L1 は正典集合（変種は正規化）、L2 は世界 5 種、L3 は 2..12 字・連番/CN/雑多禁止。
不適合は review-queue。台帳: leaf_clusters/v12_verdict_state.json"""
import json, re, sys, os, unicodedata
from pathlib import Path

BASE = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi")
OUT = BASE / "system_index"
VERD = BASE / "system_verdicts.json"
VER = os.environ.get("YJ_REG_VER", "v12")
REG = OUT / ("%s_verdict_reg.json" % VER)
REVIEW = OUT / ("%s_verdict_review.jsonl" % VER)
MAPF = OUT / "system_map.json"
STATE = OUT / ("leaf_clusters/%s_verdict_state.json" % VER)
WORLDS = ["キュトス世界", "言語魔術世界", "現代系", "メタ・コミュニティ", "横断・普遍"]
L1S = ["物語・文学", "メタ・創作活動", "人物", "神格・信仰", "地理・場所", "種族・生物", "組織・勢力",
       "技・武具", "魔術・科学の仕組み", "言語・文字", "概念・思想", "生活・文化", "世界観・宇宙論",
       "現象・出来事", "劇中文献", "劇中作品文", "物品・道具", "実世界参照・生活", "実世界参照・社会",
       "実世界参照・ゲーム", "実世界参照・芸能", "実世界参照・科学", "実世界参照・神話",
       "実世界参照・歴史・人物", "実世界参照・文学", "実世界参照・言語", "実世界参照・地理",
       "実世界参照・ブランド"]
L1_ALIAS = {"宇宙論・創世": "世界観・宇宙論", "実世界参照・歴史人物": "実世界参照・歴史・人物",
            "メタ&創作活動": "メタ・創作活動", "劇中作品文": "劇中文献"}
SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|同系\d+|同系対\d+|\(\d+\)", re.I)
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from cn_gate import find_cn as _find_cn
    def has_cn(s):
        return bool(_find_cn(s)[0])
except Exception:
    def has_cn(s):
        return False


def main():
    idmap = {}
    for sheet in sorted(OUT.glob("audit_sheet_%s_[0-9]*.md" % VER)):
        for line in sheet.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = re.search(r"##\s*(\d+)\s+(\S+)", line)
            if m:
                idmap[m.group(1).zfill(3)] = m.group(2)
    rows = []
    for i in range(1, 6):
        f = OUT / ("audit_%s_read_%d.json" % (VER, i))
        if f.is_file():
            rows += json.loads(f.read_text(encoding="utf-8"))
    sm = json.loads(MAPF.read_text(encoding="utf-8"))
    verd = json.loads(VERD.read_text(encoding="utf-8")) if VERD.is_file() else {}
    reg = json.loads(REG.read_text(encoding="utf-8")) if REG.is_file() else {}
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        state = {}
    majors = [r for r in rows if r.get("verdict") == "major"]
    print("major rows:", len(majors), flush=True)
    registered = 0
    skipped = []
    for r in majors:
        rid = str(r.get("id", "")).zfill(3)
        page = idmap.get(rid, "")
        if not page:
            skipped.append((rid, "no page"))
            continue
        fix = r.get("fix") or ""
        if isinstance(fix, dict):
            fix = "/".join(str(fix.get(k, "")) for k in ("L1", "L2", "L3"))
        fix = str(fix).strip().strip("/")
        parts = [p.strip() for p in fix.split("/")]
        if len(parts) != 3:
            skipped.append((rid, "path depth"))
            continue
        l1 = L1_ALIAS.get(parts[0], parts[0])
        l2 = parts[1]
        l3 = parts[2].replace("_", " ").strip()
        if l1 not in L1S:
            skipped.append((rid, "L1 " + l1))
            continue
        if l2 not in WORLDS:
            skipped.append((rid, "L2 " + l2))
            continue
        leaf = "%s/%s/%s" % (l1, l2, l3)
        if len(l3) < 2 or len(l3) > 12 or SEQ_RE.search(l3) or has_cn(l3) or "雑多" in l3:
            skipped.append((rid, "L3 " + l3))
            continue
        if page not in sm:
            skipped.append((rid, "page not in map"))
            continue
        reg[page] = {"now": leaf, "cause": r.get("cause", "other"),
                     "src": VER + "-audit " + rid, "ts": time_str()}
        verd[page] = {"was": sm[page], "now": leaf, "cause": r.get("cause", "other"),
                      "src": VER + "-audit " + rid}
        state[rid] = "registered"
        registered += 1
    REG.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
    VERD.write_text(json.dumps(verd, ensure_ascii=False), encoding="utf-8")
    STATE.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    with open(REVIEW, "w", encoding="utf-8") as fh:
        for rid, why in skipped:
            fh.write(json.dumps({"id": rid, "reason": why}, ensure_ascii=False) + "\n")
    print("registered:", registered, "skipped:", len(skipped), flush=True)
    for rid, why in skipped[:20]:
        print("SKIP", rid, why, flush=True)
    print("=== V12_VERDICT_REG DONE ===", flush=True)


def time_str():
    import datetime
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


if __name__ == "__main__":
    main()
