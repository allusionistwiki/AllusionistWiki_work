# -*- coding: utf-8 -*-
"""v71-A: 監査シート v7 実読判定（audit_v7_read_*.json）から major 件を system_verdicts.json へ登録する。

verdict 経路は (a) 判定文に明記された世界語/L1 語、(b) cause からの決定論写像（narr→物語・文学、
metadoc→メタ・創作活動、組織語→組織・勢力、人物→人物）、(c) L3 はページ題名語幹から生成した
主体系名（連番・CN・雑多をゲート、同一親の既存名があれば同名を使用）で組み、
検証不能な件は review-queue に残す（登録しない）。冪等: 同一 page は v7 登録で上書き、台帳は
system_index/v7_verdict_reg.json に登録来歴を持つ。"""
import json, re, sys, os, unicodedata
from pathlib import Path
from collections import Counter

VER = os.environ.get("YJ_REG_VER", "v7")
BASE = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi")
OUT = BASE / "system_index"
VERD = BASE / "system_verdicts.json"
REG = OUT / ("%s_verdict_reg.json" % VER)
REVIEW = OUT / ("%s_verdict_review.jsonl" % VER)
MAPF = OUT / "system_map.json"

WORLDS = ["キュトス世界", "言語魔術世界", "現代系", "メタ・コミュニティ", "横断・普遍"]
L1S = ["物語・文学", "メタ・創作活動", "人物", "神格・信仰", "地理・場所", "種族・生物", "組織・勢力",
       "技・武具", "魔術・科学の仕組み", "言語・文字", "概念・思想", "生活・文化", "世界観・宇宙論",
       "宇宙論・創世", "現象・出来事", "劇中文献", "劇中作品文", "物品・道具",
       "実世界参照・生活", "実世界参照・社会", "実世界参照・ゲーム", "実世界参照・芸能",
       "実世界参照・科学", "実世界参照・神話", "実世界参照・歴史・人物", "実世界参照・文学",
       "実世界参照・言語"]
NARR = ["脚本", "物語", "小説", "韻文", "詩", "童話", "台本", "会話劇", "劇中作品"]
METADOC = ["設定資料", "設定文", "劇中作品文", "世界観設定", "資料", "リスト", "解説"]
SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|同系\d+|同系対\d+", re.I)

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from cn_gate import find_cn as _find_cn
    def has_cn(s):
        return bool(_find_cn(s)[0])
except Exception:
    def has_cn(s):
        return False


def norm(s):
    return unicodedata.normalize("NFKC", (s or "")).replace(" ", "").replace("　", "")


def stem_name(page, title_hint=""):
    t = page.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    t = re.sub(r"[_・\s]*[0-9０-９]+$", "", t)
    t = re.sub(r"\(.*?\)", "", t)
    t = t.replace("_", "").strip(" ・")
    if len(t) < 2:
        t = title_hint
    t = t[:12]
    if len(t) < 2 or SEQ_RE.search(t) or has_cn(t) or "雑多" in t:
        return ""
    return t


def main():
    rows = []
    # id -> page map from the audit sheets (rows may carry only sheet ids)
    idmap = {}
    import glob as _glob
    for fi, sheet in enumerate(sorted(OUT.glob("audit_sheet_%s_[0-9]*.md" % VER))):
        for line in sheet.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = re.search(r"##\s*(\d+)\s+(\S+)", line)
            if m:
                idmap[m.group(1).zfill(3)] = m.group(2)
    for i in range(1, 6):
        f = OUT / ("audit_%s_read_%d.json" % (VER, i))
        if not f.is_file():
            continue
        for r in json.loads(f.read_text(encoding="utf-8")):
            if not r.get("page"):
                rid = str(r.get("id", "")).strip()
                r["page"] = idmap.get(rid) or idmap.get(rid.zfill(3)) or ""
            rows.append(r)
    sm = json.loads(MAPF.read_text(encoding="utf-8"))
    verd = json.loads(VERD.read_text(encoding="utf-8")) if VERD.is_file() else {}
    try:
        reg = json.loads(REG.read_text(encoding="utf-8"))
    except Exception:
        reg = {}
    leaves = {}
    for p, v in sm.items():
        leaves.setdefault(v, []).append(p)
    parent_names = {}
    for k in leaves:
        par = "/".join(k.split("/")[:-1])
        parent_names.setdefault(par, set()).add(k.split("/")[-1])

    majors = [r for r in rows if r.get("verdict") == "major"]
    print("major rows:", len(majors), flush=True)
    registered = 0
    skipped = []
    for r in majors:
        page = r.get("page", "").strip()
        rel = page  # system_map keys are face-relative like works/x.md
        if rel not in sm:
            skipped.append((r["id"], "page not in map"))
            continue
        fix = norm(r.get("fix", ""))
        cur = sm[rel]
        cur_parts = cur.split("/")
        if len(cur_parts) != 3:
            skipped.append((r["id"], "map path shape"))
            continue
        l1, l2 = cur_parts[0], cur_parts[1]
        typ = norm(r.get("type", ""))
        cause = r.get("cause", "")
        nl1 = nworld = None
        for w in WORLDS:
            if norm(w) in fix:
                nworld = w
                break
        for a in L1S:
            if norm(a) in fix:
                nl1 = a
                break
        if cause == "type" or (not nl1 and any(k in typ for k in NARR + METADOC)):
            if any(k in typ for k in NARR):
                nl1 = nl1 or "物語・文学"
            elif any(k in typ for k in METADOC):
                nl1 = nl1 or "メタ・創作活動"
        if re.search(r"教団|騎士団|連合|共和国|国家群|聖社", page) and nl1 is None:
            nl1 = "組織・勢力"
        if cause == "meta":
            nl1 = nl1 or "メタ・創作活動"
            nworld = "メタ・コミュニティ"
        if cause == "type" and nl1 == "メタ・創作活動":
            nworld = "メタ・コミュニティ"
        if cause == "seq":
            nl1 = nl1 or l1
            nworld = nworld or l2
        if not nl1:
            nl1 = l1
        if not nworld:
            nworld = l2
        parent = nl1 + "/" + nworld
        names = parent_names.get(parent, set())
        tgt = None
        if cause in ("type", "world", "meta", "layer", "other"):
            # 主体は正しい / 階層だけ直する — 葉名は現在のもの（連番サフィックス除去後）を維持
            keep = re.sub(r"[・(]\d{1,3}[)]?$", "", cur_parts[2]).strip("・")
            if len(keep) >= 2 and not SEQ_RE.search(keep) and not has_cn(keep):
                for cand in sorted(names, key=len):
                    if norm(cand) == norm(keep):
                        tgt = cand
                        break
                if tgt is None:
                    tgt = keep
        if tgt is None:
            nm = stem_name(rel)
            for cand in sorted(names, key=len):
                if norm(cand) == norm(nm):
                    tgt = cand
                    break
            if tgt is None and nm and len(nm) >= 2:
                tgt = nm
        if not tgt:
            skipped.append((r["id"], "no subject name"))
            continue
        path = parent + "/" + tgt
        verd[rel] = path
        reg[rel] = {"from": "v7-audit", "id": r["id"], "cause": cause, "was": cur, "now": path}
        parent_names.setdefault(parent, set()).add(tgt)
        registered += 1
    VERD.write_text(json.dumps(verd, ensure_ascii=False, indent=1), encoding="utf-8")
    REG.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
    REVIEW.write_text("\n".join(json.dumps({"id": a, "reason": b}, ensure_ascii=False) for a, b in skipped),
                      encoding="utf-8")
    print("registered:", registered, "skipped:", len(skipped), flush=True)
    for s in skipped[:15]:
        print("SKIP", s, flush=True)
    print("=== V7_VERDICT_REG DONE ===", flush=True)


if __name__ == "__main__":
    main()
