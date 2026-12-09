# -*- coding: utf-8 -*-
"""v70-A5: タイトル語幹が同一親の主体系グループ名と完全一致するのに別グループへ
散ったページ（連番収束の FOLD 残骸）を決定的に元の主体系へ集約する。
同一親・語幹完全一致・移動先 20 件超にならないものだけ。台帳: leaf_clusters/reunify_state.json"""
import json, re, sys, unicodedata
from pathlib import Path
from collections import Counter

W = Path(__file__).resolve().parent.parent
SM = W / "work/yuragi/system_index/system_map.json"
STATE = W / "work/yuragi/system_index/leaf_clusters" / "reunify_state.json"


def norm(s):
    return unicodedata.normalize("NFKC", s).replace(" ", "").replace("　", "")


def stem(t):
    t = re.sub(r"[_・\s]*[0-9０-９]+$", "", t)
    t = re.sub(r"\(.*?\)", "", t)
    return t.replace("_", "").strip(" ・")


def main():
    sm = json.loads(SM.read_text(encoding="utf-8"))
    pages_before = len(sm)
    try:
        done = set(json.loads(STATE.read_text(encoding="utf-8")))
    except Exception:
        done = set()
    lc = Counter(sm.values())
    names = {}
    for k in lc:
        par = "/".join(k.split("/")[:-1])
        names.setdefault(par, {})[norm(k.split("/")[-1])] = k
    moved = 0
    for p in sorted(sm):
        key = p
        if key in done:
            continue
        v = sm[p]
        par = "/".join(v.split("/")[:-1])
        s = norm(stem(p.rsplit("/", 1)[-1].rsplit(".", 1)[0]))
        if len(s) < 3:
            continue
        tgt = names.get(par, {}).get(s)
        if not tgt or tgt == v:
            done.add(key)
            continue
        if lc[tgt] + 1 > 20:
            done.add(key)
            continue
        sm[p] = tgt
        lc[tgt] += 1
        lc[v] -= 1
        moved += 1
        done.add(key)
    STATE.write_text(json.dumps(sorted(done), ensure_ascii=False), encoding="utf-8")
    SM.write_text(json.dumps(sm, ensure_ascii=False), encoding="utf-8")
    sizes = sorted(lc.values())
    print("pages:", pages_before, "->", len(sm), "leaves:", len(lc), "moved:", moved,
          "min:", sizes[0], "max:", sizes[-1], flush=True)
    print("=== REUNIFY DONE ===", flush=True)


if __name__ == "__main__":
    main()
