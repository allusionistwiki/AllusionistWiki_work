#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""dump_cross_pairs.py — 面間高類似ペア（threshold 以上）を全件台帳化する。
出力: work/yuragi/rag/cross_pairs.jsonl（a, b, sim）
段階 A の面横断クラスタのシードに使う。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import numpy as np
from yuragi_rag import RagIndex

W = Path(r"C:\Users\d5dx\Downloads\Code\AllusionistWiki_work")
OUT = W / "work" / "yuragi" / "rag" / "cross_pairs.jsonl"
THRESH = 0.86


def main():
    ri = RagIndex.load()
    idx_by_face = {"entities": [], "works": [], "allusion_entities": []}
    relmap = {}
    for i, pid in enumerate(ri.ids):
        r = ri.rows.get(pid)
        if not r:
            continue
        meta = r.get("meta", {})
        face = meta.get("face")
        rel = meta.get("rel")
        if face in idx_by_face and rel:
            idx_by_face[face].append(i)
            relmap[i] = rel
    vecs = ri.vecs
    mat = vecs / (np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-9)
    pairs = []
    for fa, fb in [("works", "entities"), ("entities", "allusion_entities"),
                   ("works", "allusion_entities")]:
        A = idx_by_face[fa]
        B = idx_by_face[fb]
        for s in range(0, len(A), 256):
            sub = mat[A[s:s + 256]] @ mat[B].T
            rs, cs = np.where(sub >= THRESH)
            for a, b in zip(rs, cs):
                pairs.append((relmap[A[s + a]], relmap[B[b]], float(sub[a, b])))
            print(fa, fb, "rows_done", min(s + 256, len(A)), "pairs", len(pairs), flush=True)
    pairs.sort(key=lambda x: -x[2])
    with OUT.open("w", encoding="utf-8") as fh:
        for a, b, s in pairs:
            fh.write(json.dumps({"a": a, "b": b, "sim": round(s, 4)}, ensure_ascii=False) + "\n")
    print("CROSS_PAIRS:", len(pairs), flush=True)


if __name__ == "__main__":
    main()
