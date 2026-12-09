# -*- coding: utf-8 -*-
"""v71-B: system_map の葉パス深度正規化（監査原因 E=4段パス・2段パス）。

- 4段 (L1/L2/L3/L4) → 3段へ: L4 を葉名として L1/L2/L4 に寄せる（同一親で同名葉があり
  20 件超になる場合は L3 を接頭にした別名、どちらも不可ならそのまま維持して報告）。
- 2段 (L1/L3) → 3段へ: 実世界参照系は 現代系、ゲーム・遊戯 は メタ・創作活動/メタ・コミュニティ、
  その他は同一 L1 の最多世界を補完（無ければ 横断・普遍）。
- 残った 1 件葉は同一 L1 内で語幹一致・残り容量のあるグループへ寄せる。
台帳: leaf_clusters/path_depth_state.json"""
import json, re, sys, unicodedata
from pathlib import Path
from collections import Counter

W = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi")
SM = W / "system_index/system_map.json"
STATE = W / "system_index/leaf_clusters" / "path_depth_state.json"
WORLDS = ["キュトス世界", "言語魔術世界", "現代系", "メタ・コミュニティ", "横断・普遍"]
SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|同系\d+|同系対\d+", re.I)


def norm(s):
    return unicodedata.normalize("NFKC", (s or "")).replace(" ", "").replace("　", "")


def stem(t):
    t = re.sub(r"[_・\s]*[0-9０-９]+$", "", t)
    return re.sub(r"\(.*?\)", "", t).replace("_", "").strip(" ・")


def main():
    sm = json.loads(SM.read_text(encoding="utf-8"))
    pages_before = len(sm)
    lc = Counter(sm.values())
    fixed4 = fixed2 = folded = 0

    def leaf_name(p):
        return p.split("/")[-1]

    def parent_of(p):
        return "/".join(p.split("/")[:2])

    # 4-seg -> 3-seg
    for p, v in list(sm.items()):
        parts = v.split("/")
        if len(parts) != 4:
            continue
        l1, l2, l3, l4 = parts
        cand = "%s/%s/%s" % (l1, l2, l4)
        if cand != v and lc[cand] + 1 > 20:
            cand = "%s/%s/%s・%s" % (l1, l2, l3, l4)
            if lc[cand] + 1 > 20:
                continue
        lc[v] -= 1
        sm[p] = cand
        lc[cand] += 1
        fixed4 += 1
    # 2-seg -> 3-seg
    for p, v in list(sm.items()):
        parts = v.split("/")
        if len(parts) != 2:
            continue
        l1, l3 = parts
        world = None
        if l1.startswith("実世界参照"):
            world = "現代系"
        elif l1 in ("ゲーム・遊戯", "遊戯"):
            cand1 = "メタ・創作活動"
            world = "メタ・コミュニティ"
            l1 = cand1
        if world is None:
            dist = Counter(x.split("/")[1] for y, x in sm.items()
                           if len(x.split("/")) == 3 and x.split("/")[0] == l1)
            world = dist.most_common(1)[0][0] if dist else "横断・普遍"
        cand = "%s/%s/%s" % (l1, world, l3)
        if lc[cand] + 1 > 20:
            cand = "%s/%s/%s後篇" % (l1, world, l3)
        lc[v] -= 1
        sm[p] = cand
        lc[cand] += 1
        fixed2 += 1
    # fold 1-page leaves into same-L1 stem-matching group with room
    singles = [k for k, c in lc.items() if 0 < c < 2]
    for leaf in singles:
        pages = [p for p, x in sm.items() if x == leaf]
        if not pages:
            continue
        l1 = leaf.split("/")[0]
        s = norm(stem(pages[0].rsplit("/", 1)[-1].rsplit(".", 1)[0]))
        best = None
        for other, c in lc.items():
            if other == leaf or c + 1 > 20:
                continue
            if c <= 0:
                continue
            if not other.startswith(l1 + "/"):
                continue
            on = norm(leaf_name(other))
            score = 10 if (on.startswith(s) or s.startswith(on)) else 0
            if best is None or score > best[1]:
                best = (other, score)
        if not best:
            print("NOCAND", leaf, flush=True)
            continue
        tgt = best[0]
        sm[pages[0]] = tgt
        lc[tgt] += 1
        lc[leaf] -= 1
        folded += 1
        print("FOLD", pages[0], "->", tgt, flush=True)
    lc = Counter(sm.values())
    STATE.write_text(json.dumps({"fixed4": fixed4, "fixed2": fixed2, "folded": folded,
                                 "ts": "v71"}, ensure_ascii=False), encoding="utf-8")
    SM.write_text(json.dumps(sm, ensure_ascii=False), encoding="utf-8")
    sizes = sorted(x for x in lc.values() if x > 0)
    seq = [k for k in lc if SEQ_RE.search(leaf_name(k))]
    depth = Counter(len(k.split("/")) for k in lc)
    print("pages:", pages_before, "->", len(sm), "leaves:", len([k for k in lc if lc[k] > 0]),
          "fixed4:", fixed4, "fixed2:", fixed2, "folded:", folded,
          "min:", sizes[0], "max:", sizes[-1], "seq_left:", len(seq), "depths:", dict(depth), flush=True)
    print("=== PATH_DEPTH DONE ===", flush=True)
    sys.exit(0 if (sizes[0] >= 2 and sizes[-1] <= 20 and not seq and set(depth) == {3}) else 1)


if __name__ == "__main__":
    main()
