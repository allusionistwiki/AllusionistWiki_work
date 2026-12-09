# -*- coding: utf-8 -*-
"""v70-A4: 1 件葉（葉ゲート min>=2 違反）の決定論解消。

同じ親の中で（1）葉のタイトル語幹と同一語幹を持つページを含む 3 件以上のグループから
最も連番の近い 1 ページを葉へ写す、（2）語幹一致が無ければ葉名と語幹が最も近いグループから
1 ページ写す。全グループが 20 件満杯の parent で 1 件葉が残る場合の収束弁。
台帳: leaf_clusters/fold_single_state.json（冪等ログ）。"""
import json, re, sys, unicodedata
from pathlib import Path
from collections import Counter

W = Path(__file__).resolve().parent.parent
SM = W / "work/yuragi/system_index/system_map.json"
STATE = W / "work/yuragi/system_index/leaf_clusters" / "fold_single_state.json"


def norm_name(nm):
    return unicodedata.normalize("NFKC", nm).replace(" ", "").replace("　", "")


def stem(t):
    t = re.sub(r"[_・\s]*[0-9０-９]+$", "", t)
    return re.sub(r"\(.*?\)", "", t).replace("_", "").strip(" ・")


def num_key(title):
    m = re.search(r"[_・\s]?([0-9０-９]{1,3})\s*$", title)
    return int(m.group(1)) if m else 0


def main():
    sm = json.loads(SM.read_text(encoding="utf-8"))
    pages_before = len(sm)
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        state = {}

    def leafmap():
        d = {}
        for p, v in sm.items():
            d.setdefault(v, []).append(p)
        return d

    lv = leafmap()
    small = [k for k, v in lv.items() if len(v) < 2]
    print("SINGLE LEAVES:", len(small), flush=True)
    fixed = 0
    for leaf in small:
        if state.get(leaf, "").startswith("fixed"):
            continue
        parts = leaf.split("/")
        if len(parts) != 3:
            continue
        parent = parts[0] + "/" + parts[1]
        my_pages = lv[leaf]
        my_stems = [stem(p.rsplit("/", 1)[-1].rsplit(".", 1)[0]) for p in my_pages]
        cand_groups = []
        for other, op in lv.items():
            if not other.startswith(parent + "/") or other == leaf:
                continue
            if len(op) < 3:
                continue
            score = 0
            for p in op:
                s = stem(p.rsplit("/", 1)[-1].rsplit(".", 1)[0])
                for ms in my_stems:
                    if ms and (s.startswith(ms) or ms.startswith(s)):
                        score += 10
                        break
            base = parts[2]
            on = norm_name(other.split("/")[-1])
            bn = norm_name(base)
            if bn and (on.startswith(bn) or bn.startswith(on)):
                score += 4
            cand_groups.append((score, len(op), other, op))
        cand_groups.sort(key=lambda x: (-x[0], -x[1]))
        moved = False
        for score, size, other, op in cand_groups:
            if size < 3:
                continue
            # pick the page numerically closest to the leaf's pages
            mynums = [num_key(p.rsplit("/", 1)[-1].rsplit(".", 1)[0]) for p in my_pages]
            pick = min(op, key=lambda p: min(abs(num_key(p.rsplit("/", 1)[-1].rsplit(".", 1)[0]) - n) for n in mynums))
            sm[pick] = leaf
            lv[leaf] = lv.get(leaf, []) + [pick]
            lv[other] = [p for p in op if p != pick]
            state[leaf] = "fixed<-" + other
            moved = True
            fixed += 1
            print("FOLDIN", pick, "->", leaf, "from", other, "score", score, flush=True)
            break
        if not moved:
            print("NOCAND", leaf, flush=True)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    SM.write_text(json.dumps(sm, ensure_ascii=False), encoding="utf-8")
    lc = Counter(sm.values())
    sizes = sorted(lc.values())
    print("pages:", pages_before, "->", len(sm), "leaves:", len(lc), "fixed:", fixed,
          "min:", sizes[0], "max:", sizes[-1], flush=True)
    print("=== FOLD_SINGLE DONE ===", flush=True)
    sys.exit(0 if sizes[0] >= 2 and sizes[-1] <= 20 and len(sm) == pages_before else 1)


if __name__ == "__main__":
    main()
