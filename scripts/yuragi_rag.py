#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""yuragi_rag: 埋め込み検索 API（原文投稿・解析ページ・監査裁定の三面検索）。
使い方:
    from yuragi_rag import RagIndex
    ix = RagIndex.load()
    for hit in ix.query("天文・地理・環境の描写", kind="post", k=5):
        print(hit["anchor"], hit["sim"], hit["text"][:80])
    ev = ix.evidence_for_page("works/xxx.md")  # 判定への証拠注入用
"""
import json
from pathlib import Path

W = Path(r"C:\Users\d5dx\Downloads\Code\AllusionistWiki_work")
OUT = W / "work" / "yuragi" / "rag"


class RagIndex:
    def __init__(self, vecs, ids, rows, model):
        self.vecs = vecs
        self.rows = {r["id"]: r for r in rows}
        self.model = model

    @classmethod
    def load(cls):
        import numpy as np
        from fastembed import TextEmbedding
        vecs = np.load(OUT / "vectors.npy")
        ids = json.loads((OUT / "embed_ids.json").read_text(encoding="utf-8"))
        rows = []
        with open(OUT / "corpus.jsonl", encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if ln:
                    rows.append(json.loads(ln))
        rowset = [r for r in rows if r["id"] in set(ids)]
        # ベクトルとレコードの対応を id で整列
        rowmap = {r["id"]: r for r in rowset}
        order = [i for i in ids if i in rowmap]
        idx = {pid: i for i, pid in enumerate(ids)}
        mat = None
        for pid in order:
            v = vecs[idx[pid]]
            mat = v[None, :] if mat is None else np.vstack([mat, v])
        if mat is None:
            raise RuntimeError("no embedded rows")
        norm = np.linalg.norm(mat, axis=1, keepdims=True)
        norm[norm == 0] = 1
        cls = object.__new__(cls)
        cls.vecs = mat / norm
        cls.ids = order
        cls.rows = rowmap
        cls.model = TextEmbedding("intfloat/multilingual-e5-large")
        return cls

    def query(self, text, kind=None, k=5, min_sim=0.0):
        import numpy as np
        q = "query: " + text[:1500]
        qv = list(self.model.embed([q]))[0].astype("float32")
        n = np.linalg.norm(qv)
        qv = qv / (n if n else 1)
        sims = self.vecs @ qv
        order = np.argsort(-sims)[:k * 4]
        out = []
        for i in order:
            if len(out) >= k:
                break
            pid = self.ids[i]
            r = self.rows.get(pid)
            if not r:
                continue
            if kind and r["kind"] != kind:
                continue
            sim = float(sims[i])
            if sim < min_sim:
                continue
            hit = {"id": pid, "kind": r["kind"], "sim": round(sim, 4),
                   "text": r["text"][:240]}
            hit.update({k2: v2 for k2, v2 in r.get("meta", {}).items()
                        if k2 in ("anchor", "uid", "n", "rel", "face", "system", "world", "author")})
            out.append(hit)
        return out

    def evidence_for_page(self, rel, k_posts=3, k_verdicts=3):
        """判定・監査への証拠注入: 対象ページ本文から近い原文 top-k と既裁定 top-k。"""
        fp = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki/content") / rel
        if not fp.is_file():
            return {"posts": [], "verdicts": []}
        import re
        raw = fp.read_text(encoding="utf-8", errors="replace")
        body = re.sub(r"^---.*?---", "", raw, count=1, flags=re.S)
        body = re.sub(r"\[\[[^\]]+\]\]", " ", body)
        body = re.sub(r"\s+", " ", body).strip()
        q = body[:1500]
        if not q:
            return {"posts": [], "verdicts": []}
        return {
            "posts": self.query(q, kind="post", k=k_posts),
            "verdicts": self.query(q, kind="verdict", k=k_verdicts),
        }


def render_evidence(ev):
    """プロンプト注入用の文字列へ整形。"""
    lines = []
    if ev.get("posts"):
        lines.append("【関連する原文投稿（参考出典）】")
        for h in ev["posts"]:
            lines.append("- [%.3f] %s :: %s" % (h["sim"], h.get("anchor", h["id"]), h["text"][:120]))
    if ev.get("verdicts"):
        lines.append("【同種の確定監査裁定（判断基準）】")
        for h in ev["verdicts"]:
            lines.append("- [%.3f] %s" % (h["sim"], h["text"][:160]))
    return "\n".join(lines)
