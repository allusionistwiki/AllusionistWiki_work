#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""analyze_wiki_structure.py — RAG ベース wiki 構造監査。
対象: published content の 4 面（entities/works/allusion_entities/topics）。
検査:
 A. 構造統計: 面別件数・リンク次数・孤立ページ
 B. 重複検出: ページ全ペア cos 類似（e5 埋め込み再利用）→ 高類似連結群
 C. 面間重複: works×entities / entities×allusion の高類似ペア
 D. 葉凝集度: system 葉内の平均類似（低=主体系不在の葉）
出力: work/yuragi/rag/structure_audit.json
"""
import json
import re
from collections import defaultdict
from pathlib import Path

import numpy as np

W = Path(r"C:\Users\d5dx\Downloads\Code\AllusionistWiki_work")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
RAG = W / "work" / "yuragi" / "rag"
OUT = RAG / "structure_audit.json"
FACES = ["entities", "works", "allusion_entities", "topics"]


def load_page_vectors():
    vecs = np.load(RAG / "vectors.npy")
    ids = json.loads((RAG / "embed_ids.json").read_text(encoding="utf-8"))
    rows = []
    with open(RAG / "corpus.jsonl", encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                rows.append(json.loads(ln))
    rowmap = {r["id"]: r for r in rows}
    recs = []
    vec_list = []
    for i, pid in enumerate(ids):
        r = rowmap.get(pid)
        if r and r["kind"] == "page":
            recs.append(r)
            vec_list.append(vecs[i])
    mat = np.stack(vec_list)
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0] = 1
    return recs, mat / norms


def link_stats():
    indeg = defaultdict(int)
    outdeg = defaultdict(int)
    edges = 0
    pages = set()
    for face in FACES:
        base = SITE / "content" / face
        if not base.is_dir():
            continue
        for f in base.rglob("*.md"):
            rel = str(f.relative_to(SITE / "content")).replace("\\", "/")
            pages.add(rel)
            try:
                txt = f.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            for m in re.finditer(r"\[\[([^\]|#]+)", txt):
                t = m.group(1).strip()
                if t and t != rel:
                    outdeg[rel] += 1
                    indeg[t] += 1
                    edges += 1
    isolated = [p for p in pages if indeg.get(p, 0) == 0 and outdeg.get(p, 0) == 0]
    no_in = [p for p in pages if indeg.get(p, 0) == 0]
    top_in = sorted(indeg.items(), key=lambda x: -x[1])[:20]
    return {
        "pages": len(pages), "edges": edges,
        "isolated": len(isolated), "no_inbound": len(no_in),
        "isolated_sample": isolated[:30],
        "top_inbound": top_in,
    }


def main():
    report = {}
    report["links"] = link_stats()
    print("link stats done", flush=True)

    recs, mat = load_page_vectors()
    print("pages embedded:", len(recs), flush=True)
    faces = np.array([r["meta"].get("face", "") for r in recs])
    rels = np.array([r["meta"].get("rel", "") for r in recs])

    DUP = 0.88
    dup_edges = []
    chunk = 512
    n = len(recs)
    for i in range(0, n, chunk):
        sub = mat[i:i+chunk] @ mat.T
        ii, jj = np.where(sub >= DUP)
        keep = jj > (ii + i)
        ii = ii[keep]
        jj = jj[keep]
        for a, b in zip(ii.tolist(), jj.tolist()):
            dup_edges.append((int(i + a), int(b), float(sub[a, b])))
        print("dup scan %d/%d pairs_found=%d" % (i + chunk, n, len(dup_edges)), flush=True)

    # 連結群（Union-Find）
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    cross = {"works_entities": [], "entities_allusion": []}
    for a, b, s in dup_edges:
        fa, fb = faces[a], faces[b]
        if fa == fb:
            union(a, b)
        if {fa, fb} == {"works", "entities"} and s >= DUP:
            cross["works_entities"].append([rels[a], rels[b], round(s, 3)])
        if {fa, fb} == {"entities", "allusion_entities"} and s >= DUP:
            cross["entities_allusion"].append([rels[a], rels[b], round(s, 3)])

    groups = defaultdict(list)
    for i in range(n):
        groups[find(i)].append(rels[i])
    dup_groups = [g for g in groups.values() if len(g) > 1]
    dup_groups.sort(key=len, reverse=True)
    report["duplicates"] = {
        "threshold": DUP,
        "same_face_pairs": len([e for e in dup_edges if faces[e[0]] == faces[e[1]]]),
        "groups": len(dup_groups),
        "group_sizes": [len(g) for g in dup_groups[:50]],
        "top_groups": [g[:8] for g in dup_groups[:25]],
    }
    report["cross_face"] = {
        "works_entities_pairs": len(cross["works_entities"]),
        "entities_allusion_pairs": len(cross["entities_allusion"]),
        "works_entities_sample": cross["works_entities"][:20],
        "entities_allusion_sample": cross["entities_allusion"][:20],
    }
    print("dup analysis done", flush=True)

    # 葉凝集度
    smap = json.loads((W / "work" / "yuragi" / "system_index" / "system_map.json").read_text(encoding="utf-8"))
    leaf_of = {}
    for i, r in enumerate(recs):
        leaf_of[i] = smap.get(r["meta"].get("rel", ""), "")
    leaf_members = defaultdict(list)
    for i, lf in leaf_of.items():
        if lf:
            leaf_members[lf].append(i)
    leaf_coh = []
    # 部分サンプリング（全葉は多い）: サム 200 葉を大きい順に
    big = sorted(leaf_members.items(), key=lambda kv: -len(kv[1]))[:200]
    for lf, members in big:
        if len(members) < 3:
            continue
        m = mat[members]
        sub = m @ m.T
        vals = sub[np.triu_indices(len(members), 1)]
        leaf_coh.append((round(float(vals.mean()), 3), len(members), lf))
    leaf_coh.sort()
    report["leaf_cohesion_sample"] = {
        "leaves_checked": len(leaf_coh),
        "lowest10": leaf_coh[:10],
        "median": leaf_coh[len(leaf_coh)//2] if leaf_coh else None,
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("STRUCT_AUDIT_DONE", flush=True)


if __name__ == "__main__":
    main()
