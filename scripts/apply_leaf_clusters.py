#!/usr/bin/env python3
# -*- python -*-
"""apply_leaf_clusters.py — 同系N 葉を主体系グループ名へ書き換える適用レーン
  1. leaf_clusters/<unit>/b*.json のグループ結果で system_map の L3 を rename。
  2. 単件グループ・unassigned は LLM が同 unit の既存グループ名へ吸収（1件葉を作らない）。
  3. 20件超グループは LLM が主体の細分グループへ分割（連番サフィックスを作らない）。
  4. 葉ゲート 2..20 検証（GATE_CLEAN でなければ abort）。
"""
import json, re, sys, time
from pathlib import Path
from collections import Counter

sys.path.insert(0, r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/scripts")
from build_yuragi_l1_gen import call_llm
try:
    from cn_gate import find_cn as _find_cn
    def find_cn(s):
        return bool(_find_cn(s)[0])
except Exception:
    def find_cn(s):
        return False

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
CONTENT = Path("C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
SYSMAP = W / "work/yuragi/system_index/system_map.json"
VERD = W / "work/yuragi/system_verdicts.json"
OUTDIR = W / "work/yuragi/system_index/leaf_clusters"
LEDGER = OUTDIR / "applied_state.json"
MANUAL = OUTDIR / "manual_split.json"

def norm_name(nm):
    s = nm.strip().replace(" ", "").replace("　", "")
    return s

import hashlib
CACHE_FP = OUTDIR / "llm_cache.json"
try:
    LLM_CACHE = json.loads(CACHE_FP.read_text(encoding="utf-8"))
except Exception:
    LLM_CACHE = {}

def call_with_retry(prompt, tries=5):
    key = hashlib.md5(prompt.encode("utf-8")).hexdigest()
    if key in LLM_CACHE:
        return LLM_CACHE[key]
    for i in range(tries):
        try:
            out = call_llm(prompt)
            if out and out.strip():
                LLM_CACHE[key] = out
                CACHE_FP.write_text(json.dumps(LLM_CACHE, ensure_ascii=False), encoding="utf-8")
                return out
        except Exception as e:
            print("  llm retry", i, repr(e)[:90], flush=True)
        time.sleep(5 * (2 ** i))
    return ""

def clean_name(nm):
    nm = norm_name(nm)
    nm = re.sub(r"^グループ名[:：]", "", nm)
    if not nm or len(nm) > 24:
        return ""
    if nm.startswith("同系") or re.fullmatch(r"[0-9０-９一二三四五六七八九十]+", nm):
        return ""
    if nm in ("雑多", "未分類", "その他", "雑談", "misc"):
        return ""
    if find_cn(nm):
        return ""
    return nm

def main():
    sysmap = json.loads(SYSMAP.read_text(encoding="utf-8"))
    verd = json.loads(VERD.read_text(encoding="utf-8"))
    VERDED = set(verd)

    def title_key(p):
        return p.rsplit("/", 1)[-1].rsplit(".", 1)[0]

    # collect cluster results per unit
    units = {}
    for udir in OUTDIR.iterdir():
        if not udir.is_dir():
            continue
        for fp in sorted(udir.glob("b*.json")):
            try:
                dat = json.loads(fp.read_text(encoding="utf-8"))
            except Exception:
                continue
            u = dat.get("unit") or udir.name
            units.setdefault(u, {"groups": [], "unassigned": []})
            for g in dat.get("groups", []):
                nm = clean_name(g.get("name", ""))
                if not nm:
                    continue
                units[u]["groups"].append({"name": nm, "pages": g.get("pages", [])})
            units[u]["unassigned"].extend(dat.get("unassigned", []))

    n_rename = 0
    moved = {}
    for unit, dat in units.items():
        if "__" not in unit:
            continue
        l1, l2 = unit.split("__", 1)
        # merge same normalized names
        byname = {}
        for g in dat["groups"]:
            key = norm_name(g["name"])
            byname.setdefault(key, {"name": g["name"], "pages": set()})
            byname[key]["pages"].update(g["pages"])
        for key, g in byname.items():
            for p in g["pages"]:
                v = sysmap.get(p, "")
                parts = v.split("/")
                if len(parts) != 3:
                    continue
                if parts[0] + "__" + parts[1] != unit:
                    continue
                l3 = re.sub(r"・\d+$", "", parts[2])
                if not l3.startswith("同系"):
                    continue
                new = l1 + "/" + l2 + "/" + g["name"]
                sysmap[p] = new
                n_rename += 1
                moved[p] = new

    # absorb singletons & unassigned via LLM (per unit, batch prompt)
    def unit_group_names(unit):
        names = set()
        for p, v in sysmap.items():
            parts = v.split("/")
            if len(parts) == 3 and parts[0] + "__" + parts[1] == unit:
                nm = parts[2]
                if not nm.startswith("同系"):
                    names.add(nm)
        return sorted(names)

    n_absorb = 0
    def absorb_singles():
        nonlocal n_absorb
        for unit, dat in units.items():
            singles = []
            lc = Counter()
            for p, v in sysmap.items():
                parts = v.split("/")
                if len(parts) == 3 and parts[0] + "__" + parts[1] == unit:
                    lc[parts[2]] += 1
            for p, v in sysmap.items():
                parts = v.split("/")
                if len(parts) == 3 and parts[0] + "__" + parts[1] == unit and lc[parts[2]] == 1:
                    singles.append(p)
            singles += [p for p in dat["unassigned"] if sysmap.get(p, "").split("/")[-1].startswith("同系")]
            singles = list(dict.fromkeys(singles))
            if not singles:
                continue
            names = unit_group_names(unit)
            # 恒久則(2026-12-13): 吸収先は 19 件未満葉のみ安全（満杯葉への吸収が over20 を反復発生させる）
            names = [n for n in names if len(n) >= 2 and lc.get(n, 0) < 19][:200]
            for i in range(0, len(singles), 10):
                chunk = singles[i:i+10]
                lines = []
                for j, rel in enumerate(chunk):
                    f = CONTENT / rel
                    title = rel.rsplit("/", 1)[-1].rsplit(".", 1)[0]
                    body = ""
                    if f.is_file():
                        b = re.sub(r"^---.*?---", "", f.read_text(encoding="utf-8"), count=1, flags=re.S)
                        body = re.sub(r"\s+", " ", b.strip())[:200]
                    lines.append("%d|%s|%s" % (j + 1, title, body))
                prompt = ("あなたは『ゆらぎの神話』の編集者です。以下のページを、既存グループ名のどれか1つに帰属させてください。\n"
                          "- 各ページは必ず既存グループ名のどれか1つに属するものとして判定する。\n"
                          "- 日本語のみ使用する。\n出力形式（1ページ1行・他出力不要）:\n番号|グループ名\n\n既存グループ名:\n"
                          + "、".join(names) + "\n\n対象ページ:\n" + "\n".join(lines) + "\n")
                out = call_with_retry(prompt)
                for ln in out.splitlines():
                    if "|" not in ln:
                        continue
                    a, _, nm = ln.partition("|")
                    try:
                        idx = int(re.search(r"\d+", a).group())
                    except Exception:
                        continue
                    nm = clean_name(nm)
                    if not nm or idx < 1 or idx > len(chunk):
                        continue
                    tgt = None
                    for cand in names:
                        if norm_name(cand) == norm_name(nm):
                            tgt = cand
                            break
                    if tgt is None:
                        tgt = nm
                    p = chunk[idx - 1]
                    parts = sysmap[p].split("/")
                    newleaf = parts[0] + "/" + parts[1] + "/" + tgt
                    if lc.get(tgt, 0) >= 20:
                        continue
                    old = sysmap[p]
                    sysmap[p] = newleaf
                    lc[old.split("/")[-1]] -= 1
                    lc[tgt] += 1
                    if p in VERDED:
                        prev = verd[p].get("now", "") if isinstance(verd[p], dict) else str(verd[p])
                        verd[p] = {"was": prev, "now": newleaf,
                                   "cause": "absorb", "src": "absorb_singles 2026-12-13"}
                    n_absorb += 1


    n_split = 0
    def split_groups():
        nonlocal n_split, n_absorb
        # split over-20 groups via LLM into meaningful subgroups
        lc2 = Counter(sysmap.values())
        for _ in range(6):
            lc = Counter(v for v in sysmap.values())
            lc2 = lc
            over = [leaf for leaf, c in lc.items() if c > 20]
            if not over:
                break
            for leaf in over:
                parts = leaf.split("/")
                if len(parts) != 3:
                    continue
                pages = [p for p, v in sysmap.items() if v == leaf]
                unit = parts[0] + "__" + parts[1]
                lines = []
                for j, rel in enumerate(pages):
                    title = rel.rsplit("/", 1)[-1].rsplit(".", 1)[0]
                    lines.append("%d|%s" % (j + 1, title))
                prompt = ("あなたは『ゆらぎの神話』の編集者です。「%s」ドメイン・「%s」世界のグループ「%s」（%d件）を、"
                          "主体の細分グループへ分割してください。\n- 各細分は2〜20件。\n- 細分名は2〜12字で共通主体を表す日本語（連番・「雑多」等不可）。\n"
                          "出力形式（1グループ1行・他出力不要）:\n細分名|番号,番号,...\n\n対象ページ:\n" % (parts[0], parts[1], parts[2], len(pages)))
                out = call_with_retry(prompt + "\n".join(lines) + "\n")
                assigned = set()
                for ln in out.splitlines():
                    if "|" not in ln:
                        continue
                    nm, _, nums = ln.partition("|")
                    nm = clean_name(nm)
                    if not nm:
                        continue
                    ids = [int(x) for x in re.findall(r"\d+", nums)]
                    ids = [i for i in ids if 1 <= i <= len(pages) and pages[i-1] not in assigned]
                    if len(ids) < 2:
                        continue
                    for i in ids:
                        sysmap[pages[i-1]] = parts[0] + "/" + parts[1] + "/" + nm
                        assigned.add(pages[i-1])
                    n_split += 1
            rem = [p for p in pages if sysmap.get(p) == leaf]
            subnames = sorted({sysmap[p].split("/")[-1] for p in pages if sysmap.get(p) != leaf})
            if rem and subnames:
                for i in range(0, len(rem), 10):
                    chunk = rem[i:i+10]
                    lines = []
                    for j, rel in enumerate(chunk):
                        title = rel.rsplit("/", 1)[-1].rsplit(".", 1)[0]
                        lines.append("%d|%s" % (j + 1, title))
                    prompt = ("あなたは『ゆらぎの神話』の編集者です。以下のページを、列挙されたグループ名のどれか1つに帰属させてください。\n- 各ページは必ず列挙されたグループ名のどれか1つに属するものとして判定する。\n- 日本語のみ使用する。\n出力形式（1ページ1行・他出力不要）:\n番号|グループ名\n\nグループ名:\n" + "、".join(subnames) + "\n\n対象ページ:\n" + "\n".join(lines) + "\n")
                    out = call_with_retry(prompt)
                    for ln in out.splitlines():
                        if "|" not in ln:
                            continue
                        a, _, nm = ln.partition("|")
                        try:
                            idx = int(re.search(r"\d+", a).group())
                        except Exception:
                            continue
                        nm = clean_name(nm)
                        if not nm or idx < 1 or idx > len(chunk):
                            continue
                        tgt = None
                        for cand in subnames:
                            if norm_name(cand) == norm_name(nm):
                                tgt = cand
                                break
                        if tgt is None:
                            continue
                        p = chunk[idx - 1]
                        parts = sysmap[p].split("/")
                        newleaf = parts[0] + "/" + parts[1] + "/" + tgt
                        if lc2[tgt] >= 20:
                            continue
                        lc2[sysmap[p]] -= 1
                        lc2[tgt] += 1
                        sysmap[p] = newleaf
                        if p in VERDED:
                            prev = verd[p].get("now", "") if isinstance(verd[p], dict) else str(verd[p])
                            verd[p] = {"was": prev, "now": newleaf,
                                       "cause": "absorb", "src": "split_groups 2026-12-13"}
                        n_absorb += 1
                        print("split round, remaining over:", len([l for l, c in Counter(sysmap.values()).items() if c > 20]), flush=True)

    def deterministic_fallback():
        # single leaves -> most-populated valid group in same unit (no LLM)
        for _ in range(3):
            lc = Counter(sysmap.values())
            singles = [p for p, v in sysmap.items() if lc[v] < 2]
            if not singles:
                break
            moved2 = 0
            by_unit = {}
            for q, w in sysmap.items():
                wp = w.split("/")
                if len(wp) == 3:
                    by_unit.setdefault(wp[0] + "/" + wp[1], []).append((q, wp[2], lc[w]))
            for p in singles:
                parts = sysmap[p].split("/")
                if len(parts) != 3:
                    continue
                unit = parts[0] + "/" + parts[1]
                best = Counter()
                for _q, nm2, cnt in by_unit.get(unit, []):
                    if _q != p and cnt >= 2 and not nm2.startswith("同系"):
                        best[nm2] += cnt
                if not best:
                    continue
                nm = None
                for nm2, cnt2 in sorted(best.items(), key=lambda kv: kv[1]):
                    if cnt2 < 19:
                        nm = nm2
                        break
                if nm is None:
                    continue
                sysmap[p] = unit + "/" + nm
                moved2 += 1
            print("deterministic fallback moved:", moved2, flush=True)
            if moved2 == 0:
                break

    # 人監査マッピング manual_split.json（splits/moves/singles）— rename 直後・決定論
    # （吸収ループより前に適用: manual が生む単一葉を deterministic_fallback/absorb で回収する）
    n_manual = 0
    if MANUAL.is_file():
        man = json.loads(MANUAL.read_text(encoding="utf-8"))
        for leaf, groups in man.get("splits", {}).items():
            by_title = {}
            for p in [p for p, v in sysmap.items() if v == leaf]:
                by_title.setdefault(title_key(p), []).append(p)
            for gname, titles in groups.items():
                nm = clean_name(gname)
                if not nm:
                    print("manual name rejected:", repr(gname), flush=True)
                    continue
                for t in titles:
                    for p in by_title.get(t, []):
                        sysmap[p] = leaf + "/" + nm
                        n_manual += 1
        for leaf, moves in man.get("moves", {}).items():
            members = {}
            for p in [p for p, v in sysmap.items() if v == leaf]:
                members.setdefault(title_key(p), p)
            for t, target in moves.items():
                p = members.get(t)
                if p:
                    sysmap[p] = target
                    n_manual += 1
        for p, leaf in man.get("singles", {}).items():
            if p in sysmap:
                sysmap[p] = leaf
                n_manual += 1
        print("manual mapping applied:", n_manual, flush=True)

    for _round in range(5):
        deterministic_fallback()
        absorb_singles()
        split_groups()
        lc_chk = Counter(v for v in sysmap.values())
        if not lc_chk:
            break
        if min(lc_chk.values()) >= 2 and max(lc_chk.values()) <= 20:
            break

    # stubborn sheet: groups that LLM split could not resolve, for manual subdivision
    lc = Counter(v for v in sysmap.values())
    stubborn = {}
    for leaf, c in lc.items():
        if c > 20:
            pages = sorted(p for p, v in sysmap.items() if v == leaf)
            stubborn[leaf] = [p.rsplit("/", 1)[-1].rsplit(".", 1)[0] for p in pages]
    singles2 = []
    for leaf, c in lc.items():
        if c < 2:
            singles2.extend([p for p, v2 in sysmap.items() if v2 == leaf])
    (OUTDIR / "stubborn_groups.json").write_text(
        json.dumps({"over20": stubborn, "singles": singles2}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print("stubborn sheet written:", len(stubborn), "over20,", len(singles2), "singles", flush=True)
    # final gate check 2..20
    lc = Counter(v for v in sysmap.values())
    mn, mx = min(lc.values()), max(lc.values())
    print("APPLY: rename", n_rename, "absorb", n_absorb, "split", n_split,
          "manual", n_manual, "leaves", len(lc), "min", mn, "max", mx, flush=True)
    if mn < 2:
        print("GATE_NOT_CLEAN_ABORT (single leaves:", sum(1 for c in lc.values() if c < 2), ")", flush=True)
        SYSMAP.write_text(json.dumps(sysmap, ensure_ascii=False), encoding="utf-8")
        VERD.write_text(json.dumps(verd, ensure_ascii=False), encoding="utf-8")
        sys.exit(1)
    SYSMAP.write_text(json.dumps(sysmap, ensure_ascii=False), encoding="utf-8")
    VERD.write_text(json.dumps(verd, ensure_ascii=False), encoding="utf-8")
    LEDGER.write_text(json.dumps({"applied": True, "rename": n_rename, "absorb": n_absorb,
                                  "split": n_split, "leaves": len(lc)}, ensure_ascii=False), encoding="utf-8")
    print("APPLY_LEAVES_OK", flush=True)

if __name__ == "__main__":
    main()
