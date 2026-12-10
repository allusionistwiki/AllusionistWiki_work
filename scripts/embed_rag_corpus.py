#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""RAG 埋め込み: work/yuragi/rag/corpus.jsonl を multilingual-e5 で埋め込み vectors.npy へ。
- 増分: content hash 台帳 embed_state.json（再生成は差分のみ）。
- 文章前缀: passage:（e5 規約）。
出力: work/yuragi/rag/vectors.npy, embed_ids.json, embed_state.json
"""
import hashlib
import json
import sys
import time
from pathlib import Path

W = Path(r"C:\Users\d5dx\Downloads\Code\AllusionistWiki_work")
OUT = W / "work" / "yuragi" / "rag"
MODEL = "intfloat/multilingual-e5-large"

sys.path.insert(0, str(W / "scripts"))


def load_corpus():
    rows = []
    with open(OUT / "corpus.jsonl", encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                rows.append(json.loads(ln))
    return rows


def main():
    from fastembed import TextEmbedding
    import numpy as np

    rows = load_corpus()
    print("corpus:", len(rows), flush=True)
    model = TextEmbedding(MODEL)
    dim = len(list(model.embed(["テスト"]))[0])
    print("dim:", dim, flush=True)

    sf = OUT / "embed_state.json"
    ids = []
    vecs = []
    try:
        prev_state = json.loads(sf.read_text(encoding="utf-8"))
    except Exception:
        prev_state = {}
    try:
        prev_ids = json.loads((OUT / "embed_ids.json").read_text(encoding="utf-8"))
        prev_vecs = np.load(OUT / "vectors.npy")
        prev_map = {pid: prev_vecs[i] for i, pid in enumerate(prev_ids)}
    except Exception:
        prev_map = {}

    todo = []
    t0 = time.time()
    for i, r in enumerate(rows):
        text = r.get("text", "")
        h = hashlib.md5((r["id"] + "\u0000" + text).encode("utf-8")).hexdigest()
        if prev_state.get(r["id"]) == h and r["id"] in prev_map:
            ids.append(r["id"])
            vecs.append(prev_map[r["id"]])
        else:
            ids.append(r["id"])
            vecs.append(None)
            todo.append((i, r))
    print("reuse:", len(rows) - len(todo), "embed:", len(todo), flush=True)

    B = 64
    state = dict(prev_state)
    for j in range(0, len(todo), B):
        chunk = todo[j:j+B]
        texts = ["passage: " + (r["text"][:1200] if r["kind"] != "verdict" else r["text"][:600]) for _, r in chunk]
        vec = model.embed(texts)
        arr = np.asarray(list(vec), dtype="float32")
        for k, (idx, r) in enumerate(chunk):
            vecs[idx] = arr[k]
            h = hashlib.md5((r["id"] + "\u0000" + r["text"]).encode("utf-8")).hexdigest()
            state[r["id"]] = h
        if j % (B * 20) == 0:
            print("embedded %d/%d (%.0fs)" % (j + len(chunk), len(todo), time.time() - t0), flush=True)
            np.save(OUT / "vectors.npy", np.stack([v for v in vecs if v is not None]))
            json.dump([i2 for i2 in ids if i2 in state], open(OUT / "embed_ids.json", "w", encoding="utf-8"), ensure_ascii=False)
            sf.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")

    np.save(OUT / "vectors.npy", np.stack(vecs))
    json.dump(ids, open(OUT / "embed_ids.json", "w", encoding="utf-8"), ensure_ascii=False)
    sf.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    print("EMBED_DONE", len(ids), flush=True)


if __name__ == "__main__":
    main()
