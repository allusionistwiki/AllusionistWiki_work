# -*- coding: utf-8 -*-
"""apply_stubborn_split.py — stubborn 過積葉（over20）の決定論分割。
system_index/leaf_clusters/stubborn_groups.json の over20 群を、同軸（1/2段目同一）の
20 未満葉へ束合 / 新葉へ移動する台帳を leaf_relocate.json に追記する。
移動先は現行 system_map の葉サイズをゲート（束合先は <20 必須）、葉名ゲートは
check_leaf_gate 基準（2..12 字・連番・CN・ASCII4 連続）を事前照合。"""
import json, re, sys, unicodedata
from pathlib import Path
from collections import Counter, defaultdict

from l2_common import norm_key
try:
    from cn_gate import find_cn as _find_cn
    def has_cn(s): return bool(_find_cn(s)[0])
except Exception:
    def has_cn(s): return False

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
BASE = W / "work/yuragi"
LC = BASE / "leaf_clusters"
SILC = BASE / "system_index" / "leaf_clusters"
SM = BASE / "system_index" / "system_map.json"
SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|No[.\s]?\d+$|同系\d+|同系対\d+", re.I)

def name_ok(name):
    if not (2 <= len(name) <= 12):
        return False
    if SEQ_RE.search(name):
        return False
    if has_cn(name):
        return False
    if re.search(r"[A-Za-z]{4,}", name):
        return False
    return True

PREFIXES = ("subjects/", "works/", "entities/", "allusion_entities/", "units/", "topics/")

def main():
    sm = json.loads(SM.read_text(encoding="utf-8"))
    rel = json.loads((LC / "leaf_relocate.json").read_text(encoding="utf-8"))
    groups = json.loads((SILC / "stubborn_groups.json").read_text(encoding="utf-8")).get("over20", {})
    sizes = Counter(v for v in sm.values() if isinstance(v, str))
    by_stem = defaultdict(list)
    for p in sm:
        stem = p.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        by_stem[stem].append(p)
    plan = json.loads((SILC / "stubborn_plan.json").read_text(encoding="utf-8"))
    sizes = Counter(v for v in sm.values() if isinstance(v, str))
    by_stem = defaultdict(list)
    for p in sm:
        by_stem[p.rsplit("/", 1)[-1].rsplit(".", 1)[0]].append(p)
    stats = Counter()
    rejects = []
    for leaf, spec in plan.items():
        axis = "/".join(leaf.split("/")[:2])
        if leaf not in groups:
            rejects.append({"leaf": leaf, "why": "not_in_stubborn"})
            continue
        members = set(groups[leaf])
        keep = set(spec.get("keep", []))
        if not (2 <= len(keep) <= 20):
            rejects.append({"leaf": leaf, "why": "keep_size_%d" % len(keep)})
            continue
        moved = members - keep
        # 束合先（同軸・20 未満既存葉）
        for tgt, items in spec.get("bundle", {}).items():
            if "/".join(tgt.split("/")[:2]) != axis:
                rejects.append({"leaf": leaf, "tgt": tgt, "why": "axis_mismatch"})
                continue
            nm = tgt.split("/")[-1]
            if tgt not in sizes and not name_ok(nm):
                rejects.append({"leaf": leaf, "tgt": tgt, "why": "leaf_name_gate"})
                continue
            room = 20 - sizes.get(tgt, 0)
            if room <= 0:
                rejects.append({"leaf": leaf, "tgt": tgt, "why": "target_full20"})
                continue
            for st in [x for x in items if x in moved][:room]:
                hits = [p for p in by_stem.get(st, []) if sm.get(p) == leaf]
                if not hits:
                    rejects.append({"leaf": leaf, "stem": st, "why": "not_in_leaf"})
                    continue
                rel[hits[0]] = tgt
                sizes[tgt] += 1
                sizes[leaf] -= 1
                stats["bundle"] += 1
                moved.discard(st)
        # 新葉
        for nm, items in spec.get("new", {}).items():
            tgt = axis + "/" + nm
            if not name_ok(nm):
                rejects.append({"leaf": leaf, "tgt": tgt, "why": "leaf_name_gate"})
                continue
            take = [x for x in items if x in moved]
            if len(take) < 2:
                rejects.append({"leaf": leaf, "tgt": tgt, "why": "new_leaf_lt2"})
                continue
            for st in take[:20]:
                hits = [p for p in by_stem.get(st, []) if sm.get(p) == leaf]
                if not hits:
                    rejects.append({"leaf": leaf, "stem": st, "why": "not_in_leaf"})
                    continue
                rel[hits[0]] = tgt
                sizes[tgt] += 1
                sizes[leaf] -= 1
                stats["new"] += 1
                moved.discard(st)
        if moved:
            rejects.append({"leaf": leaf, "why": "unplaced_%d" % len(moved), "rest": sorted(moved)[:12]})
    (LC / "leaf_relocate.json").write_text(json.dumps(rel, ensure_ascii=False, indent=1), encoding="utf-8")
    (LC / "ovf_reject.json").write_text(json.dumps(rejects, ensure_ascii=False, indent=1), encoding="utf-8")
    print("STUBBORN_SPLIT bundle=%d new=%d reject=%d" % (stats["bundle"], stats["new"], len(rejects)))
    for r in rejects[:14]:
        print("REJ", json.dumps(r, ensure_ascii=False)[:170])

if __name__ == "__main__":
    main()
