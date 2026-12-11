# -*- coding: utf-8 -*-
"""v89 残 11 SKIP 葉 EXTRA 調整レーン。

gen relax で「no name」で残った 葉・NN 分割葉のうち、主体名が既に主体系名そのもの
（同系N 連番でなく 飛来神群/キュトス71姉妹/アルセス/魔法少女きゆら 型）のものは
同一主体の継続分割であるため、決定論で主体葉本体（親階層の同名葉）へ吸収する。
主体葉が存在しない連番葉（同系90 系）は対象外（gen 再試行キュー側）。
台帳: leaf_clusters/extra_absorb_state.json（冪等）。"""
import json, re, sys
from pathlib import Path
from collections import Counter

W = Path(__file__).resolve().parent.parent
SM = W / "work/yuragi/system_index/system_map.json"
STATE = W / "work/yuragi/system_index/leaf_clusters/extra_absorb_state.json"
SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|同系\d+|同系対\d+", re.I)


def main():
    sm = json.loads(SM.read_text(encoding="utf-8"))
    try:
        st = json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        st = {}
    lc = Counter(sm.values())
    targets = [
        "神格・信仰/キュトス世界/飛来神群・02",
        "メタ・創作活動/メタ・コミュニティ/キュトス71姉妹・01",
        "メタ・創作活動/メタ・コミュニティ/アルセス・02",
        "物語・文学/現代系/魔法少女きゆら・01",
    ]
    moved = 0
    for leaf in targets:
        if leaf not in lc:
            continue
        base = re.sub(r"[・(]\d{1,3}[)]?$", "", leaf).strip("・")
        if base not in lc:
            print("NOBASE", leaf)
            continue
        if lc[base] + lc[leaf] > 20:
            print("OVER20", leaf, "->", base)
            continue
        for page, l in list(sm.items()):
            if l == leaf:
                sm[page] = base
                st[page] = base
                moved += 1
        print("ABSORB", leaf, "->", base, "n=%d" % lc[leaf])
        del lc[leaf]
        lc[base] += 0
    lc2 = Counter(sm.values())
    sizes = sorted(lc2.values())
    seq_left = [k for k in lc2 if SEQ_RE.search(k.split("/")[-1])]
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    SM.write_text(json.dumps(sm, ensure_ascii=False, indent=1), encoding="utf-8")
    print("pages=%d leaves=%d moved=%d min=%d max=%d seq_left=%d" %
          (len(sm), len(lc2), moved, sizes[0], sizes[-1], len(seq_left)))
    print("=== EXTRA_ABSORB DONE ===")


main()
