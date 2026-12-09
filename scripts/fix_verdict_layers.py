# -*- coding: utf-8 -*-
"""v70-B: 主体系 group の階層配置を verdict 世界へ追従させる決定論 pass。
規則: leaf 名 == audit_verdicts の主体名（完全一致・NFKC+記号除去）なら、
その leaf 全ページを verdict 世界の階層へ移動。合并先で 20 超なら保留（報告）。
台帳: leaf_clusters/verdict_layer_state.json（冪等）"""
import json, re, sys, unicodedata
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parent.parent / "work" / "yuragi"
OUT = BASE / "system_index"
SM = OUT / "system_map.json"
VERD = BASE / "audit_verdicts.json"
STATE = OUT / "leaf_clusters" / "verdict_layer_state.json"
WORLDS = {"キュトス世界", "言語魔術世界", "現代系", "メタ・コミュニティ", "横断・普遍"}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).lower()
    return re.sub(r"[\s\u3000・・\-_()（）\[\]【】]+", "", s)


def main():
    sm = json.loads(SM.read_text(encoding="utf-8"))
    verd_raw = json.loads(VERD.read_text(encoding="utf-8"))
    verd = {norm(k): w for k, w in verd_raw.items() if w in WORLDS}
    done = json.loads(STATE.read_text(encoding="utf-8")) if STATE.is_file() else {}

    leaves = {}
    for p, v in sm.items():
        leaves.setdefault(v, []).append(p)
    leaf_names = {norm(k.split("/")[-1]): k for k in leaves}

    moved = held = 0
    for ln, lv in sorted(leaf_names.items()):
        if lv in done:
            continue
        w = verd.get(ln)
        if not w:
            continue
        parts = lv.split("/")
        if len(parts) < 3 or parts[1] == w:
            done[lv] = "keep"
            continue
        target = parts[0] + "/" + w + "/" + "/".join(parts[2:])
        tgt_pages = leaves.get(target, [])
        if len(tgt_pages) + len(leaves[lv]) > 20:
            print("HOLD(merge>20):", lv, "->", target, len(tgt_pages), "+", len(leaves[lv]), flush=True)
            done[lv] = "hold"
            held += 1
            continue
        for p in leaves[lv]:
            sm[p] = target
        leaves.setdefault(target, []).extend(leaves.pop(lv))
        done[lv] = "moved->" + target
        moved += 1
        print("MOVE", lv, "->", target, flush=True)
        STATE.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
        SM.write_text(json.dumps(sm, ensure_ascii=False, indent=1), encoding="utf-8")

    lc = Counter(sm.values())
    seq_left = [k for k in lc if re.search(r"同系|・\d{1,3}$|対\d+$", k.split("/")[-1])]
    print("DONE moved:", moved, "held:", held,
          "leaves:", len(lc), "min:", min(lc.values()), "max:", max(lc.values()),
          "seq_left:", len(seq_left), flush=True)
    print("=== VERDICT_LAYER DONE ===", flush=True)


if __name__ == "__main__":
    main()
