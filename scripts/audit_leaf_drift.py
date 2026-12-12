#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""audit_leaf_drift.py — 葉主体ズレ監査（v6new 最大因「葉ズレ」への台帳レーン）。

モード:
  --build [--ver ldrift1]        層化 500 葉サンプリング→監査シート md 生成（決定論・LLM 不使用）
  --read  [--ver ldrift1] [--max N]  シート 6 件バッチ直列 LLM 判定（resume 対応・YJ_CTX/YJ_RAG 必須）
  --stats [--ver ldrift1]        判定集計→gate_ledger['leaf_drift'] 記録 + leaf_clusters/leaf_relocate.json 生成

出力:
  system_index/audit_sheet_ldrift1.md
  system_index/audit_ldrift1_read.jsonl   {"id":"<leaf序号>:<page序号>","leaf","page","v":"ok|drift"[,"t"]}
  leaf_clusters/leaf_relocate.json        {page: target_leaf}（drift かつ target が既存葉・現行と相違）
Strata 直列 1 本。YJ_CTX=1 YJ_RAG=1 必須（未設定なら run を拒否）。
"""
import argparse
import json
import os
import random
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
BASE = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
OUT = BASE / "system_index"
SM = OUT / "system_map.json"
LC = BASE / "leaf_clusters"
LEDGER = BASE / "gate_ledger.json"
SEED = 20271214
N_LEAVES = 500
BATCH = 6
WORLDS = ["キュトス世界", "言語魔術世界", "現代系", "メタ・コミュニティ", "横断・普遍"]
SEQ_RE = re.compile(r"同系\d|^\d+$|第\d+$|\(\d+\)$")


def jl(fp):
    rows = []
    if not Path(fp).is_file():
        return rows
    with open(fp, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                rows.append(json.loads(ln))
            except Exception:
                pass
    return rows


def load_map():
    sm = json.loads(SM.read_text(encoding="utf-8"))
    leaves = defaultdict(list)
    for page, path in sm.items():
        p = str(path)
        parts = p.split("/")
        if len(parts) == 3:
            leaves[p].append(page)
    return leaves


def resolve_page(page):
    """old 面移設（content/old/）と subjects 面新配置の両方に対応して本文実体を探す。"""
    stem = page.rsplit("/", 1)[-1][:-3]
    cands = [SITE / "content" / page,
             SITE / "content" / "old" / page,
             SITE / "content" / "subjects" / (stem + ".md")]
    for fp in cands:
        if fp.is_file():
            return fp
    return None


def page_snippet(page):
    """frontmatter title + 本文先頭 100 字（frontmatter/見出し/リンク記号除去）。"""
    fp = resolve_page(page)
    if fp is None:
        return ("", "")
    try:
        s = fp.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ("", "")
    title = ""
    body = s
    m = re.match(r"^---\r?\n(.*?\r?\n)---\r?\n", s, re.S)
    if m:
        fm = m.group(1)
        body = s[m.end():]
        t = re.search(r"^title:\s*(.+)$", fm, re.M)
        if t:
            title = t.group(1).strip().strip('"').strip("'")
    if not title:
        title = page.rsplit("/", 1)[-1][:-3]
    body = re.sub(r"```.*?```", " ", body, flags=re.S)
    body = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", body)
    body = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", body)
    body = re.sub(r"\[\[([^\]]+)\]\]", r"\1", body)
    body = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", body)
    body = re.sub(r"^#+\s.*$", " ", body, flags=re.M)
    body = re.sub(r"<a id=[^>]*></a>", " ", body)
    body = re.sub(r"\s+", " ", body).strip()
    return title, body[:100]


def stratified_sample(leaves):
    """層 = L1（最頻 1 段）。葉数比例で 500 葉、層ごとの最低 2 葉を保証し、
    同一 L2 の葉が連続で全層を占めぬよう L1 層内の均等間隔索引を使う。"""
    rng = random.Random(SEED)
    byl1 = defaultdict(list)
    for leaf in leaves:
        byl1[leaf.split("/")[0]].append(leaf)
    for l1 in byl1:
        byl1[l1].sort()
    total = len(leaves)
    picked = []
    for l1, ls in sorted(byl1.items()):
        quota = max(2, round(N_LEAVES * len(ls) / total))
        step = max(1, len(ls) // quota)
        idx = list(range(0, len(ls), step))[:quota]
        picked.extend(ls[i] for i in idx)
    rng.shuffle(picked)
    picked = picked[:N_LEAVES]
    return picked


def leaf_index_for(l1, leaves, topn=25):
    from collections import Counter
    c = Counter()
    for leaf in leaves:
        p = leaf.split("/")
        if len(p) == 3 and p[0] == l1:
            c[leaf] += 1
    return [n for n, _ in c.most_common(topn)]


def build(ver):
    leaves_map = load_map()
    picked = stratified_sample(leaves_map)
    with open(SM, encoding="utf-8") as f:
        pass
    out = OUT / ("audit_sheet_%s.md" % ver)
    n = 0
    with open(out, "w", encoding="utf-8") as f:
        f.write("# leaf drift audit sheet %s (seed %d, %d leaves)\n\n" % (ver, SEED, len(picked)))
        for li, leaf in enumerate(picked):
            pages = sorted(leaves_map[leaf])[:20]
            f.write("## %03d %s\n" % (li, leaf))
            for pi, pg in enumerate(pages):
                title, body = page_snippet(pg)
                f.write("### %d %s\n" % (pi, pg))
                f.write("TITLE: %s\nBODY100: %s\n" % (title, body))
            f.write("\n")
            n += 1
    print("SHEET_BUILD leaves=%d out=%s" % (n, out), flush=True)


def parse_rows(txt, ids):
    i = txt.find("{")
    if i < 0:
        return None
    try:
        d, _ = json.JSONDecoder().raw_decode(txt[i:])
    except Exception:
        return None
    if not isinstance(d, dict):
        return None
    rows = d.get("rows")
    if not isinstance(rows, list):
        return None
    out = {}
    for item in rows:
        if isinstance(item, dict):
            rid = str(item.get("id", ""))
            v = str(item.get("v", item.get("verdict", ""))).lower()
            t = str(item.get("t", item.get("target", ""))).strip()
        elif isinstance(item, str):
            parts = item.split("|")
            rid = parts[0].strip()
            v = parts[1].strip().lower() if len(parts) > 1 else ""
            t = parts[2].strip() if len(parts) > 2 else ""
        else:
            continue
        if rid not in ids:
            # sheet ids are zero-padded ("%03d:%d"); the model copies the prompt
            # example "0:1" verbatim -> normalize int parts to the sheet's format
            c = rid.split(":")
            if len(c) == 2 and c[0].strip().isdigit() and c[1].strip().isdigit():
                rid = "%s:%s" % ("%03d" % int(c[0]), int(c[1]))
        if rid not in ids:
            continue
        if v not in ("ok", "drift"):
            continue
        out[rid] = (v, t)
    if len(out) < len(ids):
        return None
    return out


def read(ver, maxn):
    if os.environ.get("YJ_CTX") != "1" or os.environ.get("YJ_RAG") != "1":
        print("REFUSE: YJ_CTX=1 and YJ_RAG=1 are required")
        return 1
    from build_yuragi_l1_gen import call_llm  # noqa: E402
    from post_context import page_context  # noqa: E402
    sheet = OUT / ("audit_sheet_%s.md" % ver)
    txt = sheet.read_text(encoding="utf-8", errors="ignore")
    blocks = re.split(r"^## ", txt, flags=re.M)[1:]
    jobs = []
    for b in blocks:
        m = re.match(r"(\d{3})\s+(\S+)", b)
        if not m:
            continue
        li, leaf = m.group(1), m.group(2)
        pgs = re.findall(r"^### (\d+) (\S+)", b, flags=re.M)
        bodymap = {}
        for pm in re.finditer(r"### \d+ \S+\nTITLE: (.*)\nBODY100: (.*)", b):
            pass
        # per-page snippets
        items = []
        for seg in re.split(r"^### ", b, flags=re.M)[1:]:
            mm = re.match(r"(\d+) (\S+)", seg)
            if not mm:
                continue
            pi, pg = mm.group(1), mm.group(2)
            tm = re.search(r"TITLE: (.*)", seg)
            bm = re.search(r"BODY100: (.*)", seg)
            items.append({"id": "%s:%s" % (li, pi), "page": pg,
                          "title": tm.group(1) if tm else "",
                          "body": bm.group(1) if bm else ""})
        for k in range(0, len(items), BATCH):
            jobs.append((leaf, items[k:k + BATCH]))
    outp = OUT / ("audit_%s_read.jsonl" % ver)
    done = {r["id"] for r in jl(outp)}
    jobs = [(lf, its) for lf, its in jobs if all(it["id"] not in done for it in its)]
    if maxn:
        jobs = jobs[:maxn]
    print("BATCHES=%d (skip done=%d)" % (len(jobs), len(done)), flush=True)
    leaves_map = load_map()
    idx_cache = {}
    PROMPT_HEAD = (
        "あなたは『ゆらぎの神話』system 軸の葉監査裁定者です。葉 LEAF の主体集団に"
        "各ページが一致するか 1 件ずつ判定し、JSON オブジェクト 1 行だけ出力（説明文不要）。\n"
        '形式: {"rows":["000:1|ok","000:2|drift|L1/L2/葉名"]}（id は対象行の id= を逐語で使う）\n'
        "基準:\n"
        "1. 葉名（L3）が指す主体集団とページ主題が一致するなら ok。\n"
        "2. 不一致なら drift とし、3 番目にそのページが属すべき既存葉フルパス（L1/L2/L3）を提示。"
        "既存葉索引に無い主体は new。\n"
        "3. 原文文脈（前后10投稿）と検索証拠をrootに判定する。ページタイトルだけでは決めない。外部知識を使わない。\n"
        "4. 世界は現行ページ frontmatter の world を尊重し変えない（葉の移動のみ）。\n")
    fail = 0
    for lf, its in jobs:
        l1 = lf.split("/")[0]
        if l1 not in idx_cache:
            idx_cache[l1] = leaf_index_for(l1, leaves_map)
        prompt = PROMPT_HEAD + "葉: %s\n既存葉索引（same L1・ページ数順）: %s\n対象:\n" % (
            lf, "、".join(idx_cache[l1]))
        for it in its:
            prompt += "--- id=%s page=%s\nTITLE: %s\nBODY100: %s\n" % (
                it["id"], it["page"], it["title"], it["body"])
            try:
                fp = resolve_page(it["page"])
                s = fp.read_text(encoding="utf-8", errors="ignore") if fp else ""
                ctx = page_context(s, span=10, per_post=90, anchor_per=300, max_anchors=1) if s else ""
            except Exception:
                ctx = ""
            if ctx:
                prompt += "原文スレッド文脈（前後10投稿）:\n%s\n" % ctx
            try:
                from yuragi_rag import RagIndex
                ridx = idx_cache.setdefault("__rag__", RagIndex.load())
                ev = ridx.query(it["title"] + " " + it["body"][:200], kind="post", k=2)
                prompt += "検索証拠:\n" + "\n".join(
                    "- 原文出現 [%.3f] %s :: %s" % (
                        h.get("sim", 0), str(h.get("anchor", h.get("id", ""))).replace("full/", ""),
                        h.get("text", "")[:120]) for h in ev) + "\n"
            except Exception:
                pass
        ids = {it["id"] for it in its}
        rows = None
        for attempt in range(4):
            try:
                resp = call_llm(prompt, max_tokens=600)
                rows = parse_rows(resp, ids)
            except Exception:
                rows = None
            if rows:
                break
            time.sleep(5 * (2 ** attempt))
        if not rows:
            fail += 1
            print("FAILBATCH %s" % lf, flush=True)
            continue
        with open(outp, "a", encoding="utf-8") as f:
            for it in its:
                v, t = rows[it["id"]]
                f.write(json.dumps({"id": it["id"], "leaf": lf, "page": it["page"],
                                    "v": v, "t": t}, ensure_ascii=False) + "\n")
        print("BATCH_OK %s n=%d ok=%d drift=%d" % (
            lf, len(its), sum(1 for v, _ in rows.values() if v == "ok"),
            sum(1 for v, _ in rows.values() if v == "drift")), flush=True)
        time.sleep(1)
    print("READ_DONE ver=%s fail_batches=%d" % (ver, fail), flush=True)
    print("=== LEAF_DRIFT READ DONE ===", flush=True)
    return 0


def valid_target(t, leaves_map):
    if not t or t == "new":
        return None
    parts = t.split("/")
    if len(parts) != 3:
        return None
    leaf = "/".join(parts)
    if leaf not in leaves_map:
        return None
    l3 = parts[2]
    if len(l3) < 2 or SEQ_RE.search(l3):
        return None
    return leaf


def stats(ver):
    rows = jl(OUT / ("audit_%s_read.jsonl" % ver))
    if not rows:
        print("NO ROWS")
        return 1
    leaves_map = load_map()
    per_leaf = defaultdict(lambda: [0, 0, 0])
    relocate = {}
    for r in rows:
        lf = r.get("leaf")
        per_leaf[lf][0] += 1
        if r.get("v") == "drift":
            per_leaf[lf][1] += 1
            tgt = valid_target(str(r.get("t", "")), leaves_map)
            if tgt and tgt != lf:
                relocate[str(r.get("page"))] = tgt
    nleaf = len(per_leaf)
    drift_leaves = sum(1 for a, b, _ in per_leaf.values() if a and b / a >= 0.3)
    npages = sum(a for a, _, _ in per_leaf.values())
    ndrift = sum(b for a, b, _ in per_leaf.values())
    summary = {
        "ver": ver,
        "date": time.strftime("%Y-%m-%dT%H:%M"),
        "leaves_audited": nleaf,
        "pages_audited": npages,
        "drift_pages": ndrift,
        "drift_page_ratio": round(100.0 * ndrift / max(1, npages), 1),
        "drift_leaves_ge30pct": drift_leaves,
        "relocate_pages": len(relocate),
    }
    print(json.dumps(summary, ensure_ascii=False))
    LC.mkdir(exist_ok=True)
    (LC / "leaf_relocate.json").write_text(
        json.dumps(relocate, ensure_ascii=False, indent=1), encoding="utf-8")
    led = json.loads(LEDGER.read_text(encoding="utf-8"))
    led["leaf_drift"] = summary
    LEDGER.write_text(json.dumps(led, ensure_ascii=False, indent=1), encoding="utf-8")
    print("STATS_WRITTEN leaf_drift + leaf_relocate.json(%d)" % len(relocate), flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--read", action="store_true")
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--ver", default="ldrift1")
    ap.add_argument("--max", type=int, default=0)
    a = ap.parse_args()
    if a.build:
        build(a.ver)
    if a.read:
        sys.exit(read(a.ver, a.max))
    if a.stats:
        sys.exit(stats(a.ver))


if __name__ == "__main__":
    main()
