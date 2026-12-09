# -*- coding: utf-8 -*-
"""v71-A: v7 監査で登録した 180 件の裁定を、現行（v70 で収束済み）の system_map へ増分で適用する。

台帳 v7_verdict_reg.json の now 経路のみを使う（旧 system_verdicts の 同系N 経路は再導入しない）。
移動先の葉が 20 件を超える場合は同親の主体系グループへ「後篇/外伝/設定資料」系の区別語で作り、
1 件葉は作らない（同親の同語幹グループへ寄せる）。台帳: leaf_clusters/v7_apply_state.json"""
import json, re, sys, os, unicodedata
from pathlib import Path
from collections import Counter

VER = os.environ.get("YJ_REG_VER", "v7")
W = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi")
SM = W / "system_index/system_map.json"
REG = W / ("system_index/%s_verdict_reg.json" % VER)
STATE = W / ("system_index/leaf_clusters/%s_apply_state.json" % VER)
SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|同系\d+|同系対\d+", re.I)


def norm(s):
    return unicodedata.normalize("NFKC", (s or "")).replace(" ", "").replace("　", "")


def main():
    sm = json.loads(SM.read_text(encoding="utf-8"))
    pages_before = len(sm)
    reg = json.loads(REG.read_text(encoding="utf-8"))
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        state = {}
    lc = Counter(sm.values())
    moved = held = 0
    suffixes = ["後篇", "外伝", "設定資料", "断章", "続編", "資料"]
    for page, rec in sorted(reg.items()):
        if page in state:
            continue
        tgt = rec.get("now", "")
        parts = tgt.split("/")
        if len(parts) != 3 or page not in sm:
            state[page] = "skip"
            continue
        leaf = parts[0] + "/" + parts[1] + "/" + re.sub(r"[・(]\d{1,3}[)]?$", "", parts[2]).strip("・")
        if leaf == sm[page]:
            state[page] = "noop"
            continue
        placed = None
        if lc[leaf] + 1 <= 20:
            placed = leaf
        else:
            for s in suffixes:
                cand = leaf + s
                if lc[cand] + 1 <= 20:
                    placed = cand
                    break
        if placed is None:
            # same-parent same-stem group with room
            par = "/".join(leaf.split("/")[:-1])
            stem = norm(leaf.split("/")[-1])
            best = None
            for other in lc:
                if not other.startswith(par + "/"):
                    continue
                if lc[other] + 1 > 20:
                    continue
                on = norm(other.split("/")[-1])
                if stem and (on.startswith(stem) or stem.startswith(on)):
                    best = other
                    break
            if best is None:
                state[page] = "held"
                held += 1
                print("HELD", page, "->", leaf, flush=True)
                continue
            placed = best
        old = sm[page]
        sm[page] = placed
        lc[placed] += 1
        lc[old] -= 1
        state[page] = "moved->" + placed
        moved += 1
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    SM.write_text(json.dumps(sm, ensure_ascii=False), encoding="utf-8")
    lc2 = Counter(sm.values())
    sizes = sorted(lc2.values())
    seq = [k for k in lc2 if SEQ_RE.search(k.split("/")[-1])]
    print("pages:", pages_before, "->", len(sm), "leaves:", len(lc2), "moved:", moved, "held:", held,
          "min:", sizes[0], "max:", sizes[-1], "seq_left:", len(seq), flush=True)
    print("=== V7_APPLY DONE ===", flush=True)


if __name__ == "__main__":
    main()
