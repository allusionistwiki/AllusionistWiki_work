#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_system_audit_sheet.py — system 軸 500 件層化監査シート（決定論生成）
層化: works 設定資料 200 / works 物語系 100 / entities 100 / allusion 50 / topics 50。
1 行 = slug + 本文抜粋 260 字 + 付与 system path。seed 固定で再現可能。
出力: work/yuragi/system_index/audit_sheet_v1.md（100 件 × 5 ファイルに分割）
"""
import json, random, re
from pathlib import Path

CONTENT = Path("C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
OUT = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi/system_index")
import os
SEED = int(os.environ.get("YJ_AUDIT_SEED", "20271209"))
VER = os.environ.get("YJ_AUDIT_VER", "v2")
sys_map = json.loads((OUT / "system_map.json").read_text(encoding="utf-8"))

def fm_get(k, s):
    m = re.search(r'^%s: "?([^"\n]+)' % k, s, re.M)
    return m.group(1).strip() if m else ""

def excerpt(s, n=260):
    b = re.sub(r'^---.*?---', '', s, count=1, flags=re.S)
    b = re.sub(r'\s+', ' ', b.strip())
    return b[:n]

def pool(dirrel, pred=None):
    rows = []
    for rel, path in sys_map.items():
        if not rel.startswith(dirrel):
            continue
        p = CONTENT / rel
        if not p.is_file():
            p_old = CONTENT / "old" / rel
            if p_old.is_file():
                p = p_old
        if not p.is_file():
            continue
        s = p.read_text(encoding="utf-8", errors="ignore")
        t = fm_get("type", s[:600])
        if pred and not pred(t):
            continue
        rows.append((rel, path, t, excerpt(s)))
    return rows

ws = pool("works/", lambda t: "設定" in t)
wn = pool("works/", lambda t: "設定" not in t)
en = pool("entities/")
al = pool("allusion_entities/")
tp = pool("topics/")
rng = random.Random(SEED)
def take(p, n):
    p = sorted(p, key=lambda r: r[0])
    rng.shuffle(p)
    return p[:n]
sample = take(ws, 200) + take(wn, 100) + take(en, 100) + take(al, 50) + take(tp, 50)
rng.shuffle(sample)
print("pools:", len(ws), len(wn), len(en), len(al), len(tp), "sample:", len(sample))

chunks = [sample[i:i+100] for i in range(0, len(sample), 100)]
RAG = None
if os.environ.get("YJ_RAG") == "1":
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).parent))
    from yuragi_rag import RagIndex
    RAG = RagIndex.load()
    print("RAG evidence enabled", flush=True)
for ci, ch in enumerate(chunks):
    lines = [f"# system 監査シート v1 分割 {ci+1}/5（seed {SEED}・major 判定用）", ""]
    for i, (rel, path, t, ex) in enumerate(ch):
        lines.append(f"## {ci*100+i+1:03d} {rel} | type={t}")
        lines.append(f"system: {path}")
        lines.append(ex)
        if RAG is not None:
            try:
                ev = RAG.evidence_for_page(rel, k_posts=2, k_verdicts=1)
                evl = []
                for h in ev["posts"]:
                    evl.append("- 原文参考 [%.3f] full/%s :: %s" % (h["sim"], h.get("anchor", h["id"]).replace("full/", ""), h["text"][:100]))
                for h in ev["verdicts"]:
                    evl.append("- 同種裁定 [%.3f] %s" % (h["sim"], h["text"][:140]))
                if evl:
                    lines.append("【検索証拠】")
                    lines.extend(evl)
            except Exception as e:
                print("rag fail", rel, repr(e)[:60], flush=True)
        lines.append("")
    (OUT / Path("audit_sheet_%s_%d.md" % (VER, ci+1))).write_text("\n".join(lines), encoding="utf-8")
    print("wrote", OUT / Path("audit_sheet_%s_%d.md" % (VER, ci+1)), len(ch))
