#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""extract_newwiki_l0_quotes.py — 段階B gap 回収レーン（決定論・非 Strata）。

対象: build_newwiki_subject_pages.py で no_quotes になった群（面ページに逐語引用形式が無い群）。
做法: 主題の総称（disp・成員 stem・面ページ frontmatter title/term）を L0 原文
     （units.jsonl の各 structured.jsonl の post_no+body）で逐語検索し、
     文境界で切り出した原文引用＋(uid, post_no) を台帳へ書く。
出力: work/yuragi/newwiki/subject_pages/l0_quotes.jsonl
  {"subject":<group norm key>,"disp":..,"uid":..,"post":N,"quote":原文逐語}
検証: 引用は norm(body) の連続部分文字列（＝生成器の逐語ゲートと同一 norm）。
env: YJ_LQ_LIMIT=対象群上限 / YJ_LQ_UNITS_CAP=1主題あたり篇上限(既定30) / YJ_LQ_CAP=1篇あたり引用上限(既定2)
"""
import json
import os
import re
import sys
import time
from collections import defaultdict, Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_newwiki_subject_pages as gen  # noqa: E402
from cn_gate import find_cn  # noqa: E402

OUT = gen.OUTROOT / "l0_quotes.jsonl"
norm = gen.norm
SEQ_RE = gen.SEQ_RE


def term_surfaces(disp, pages):
    """主題の検索面（原文に現れうる表記）集合。"""
    s = set()
    def add(t):
        t = str(t or "").strip()
        t = re.sub(r"[_\-]\d+$", "", t)
        t = re.sub(r"[（(].*?[)）]", "", t)
        t = t.replace("【", "").replace("】", "").replace("「", "").replace("」", "")
        t = t.replace("_", "")
        t = t.strip()
        if len(t) < 2 or len(t) > 30:
            return
        nt = norm(t)
        # 英語-only 短文は部分語 False hit（mp→ＷＭＰ 型）→ 3 字以上のみ
        if re.fullmatch(r"[a-z0-9]+", nt.lower()):
            if len(nt) < 3:
                return
        if SEQ_RE.search(t):
            return
        if re.fullmatch(r"[\W_]+", t):
            return
        if find_cn(t)[0]:
            return
        s.add(t)
    add(disp)
    for spec in sorted(pages):
        stem = spec.rsplit("/", 1)[-1][:-3]
        add(stem)
        face, _, _ = spec.partition("/")
        p = gen.SITE / "content" / face / (stem + ".md")
        if not p.is_file():
            p = gen.SITE / "content" / "old" / face / (stem + ".md")  # v118 面移動後の旧面位置
        if p.is_file():
            head = p.read_text(encoding="utf-8", errors="ignore")[:900]
            add(gen.fm_get("title", head))
            add(gen.fm_get("term", head))
    return s


def norm_with_map(s):
    """norm() と同じ除去規則で正規化し、正規化位置→原文 index の対応表を返す。"""
    out_chars = []
    idx = []
    for i, ch in enumerate(s):
        n = gen.unicodedata.normalize("NFKC", ch)
        for c in n:
            if re.match(r"[\s\u3000,、,・]", c):
                continue
            out_chars.append(c)
            idx.append(i)
    return "".join(out_chars), idx


def extract_window(body, oi, ln):
    """原文 index 起点の一致から文境界へ拡張した逐語引用を作る。"""
    ls = oi
    guard = 0
    while ls > 0 and guard < 90:
        c = body[ls - 1]
        if c in "。!？！?\n":
            break
        ls -= 1
        guard += 1
    re_ = oi + ln
    guard = 0
    while re_ < len(body) and guard < 200:
        c = body[re_]
        re_ += 1
        if c in "。!？！?\n":
            break
        guard += 1
    q = body[ls:re_].strip()
    return q


def iter_posts():
    by_id, _, lat = gen.unit_index()
    for uid, u in sorted(by_id.items()):
        src = u.get("source", "")
        rp = u.get("raw_path") or ""
        if src == "jbbs":
            d = gen.SITE / "raw" / "bbs" / rp.rsplit("/", 1)[0]
        elif src == "mixi":
            d = gen.SITE / "raw" / "bbs" / "mixi/373088" / u.get("title", "")
        else:
            d = gen.SITE / "raw" / "bbs" / "hatena_flicker"
        for r in gen.jl(d / "structured.jsonl"):
            body = r.get("body") or ""
            post = r.get("post_no")
            if not body or not post:
                continue
            yield uid, int(post), body


def main():
    t0 = time.time()
    limit = int(os.environ.get("YJ_LQ_LIMIT", "0"))
    ucap = int(os.environ.get("YJ_LQ_UNITS_CAP", "30"))
    qcap = int(os.environ.get("YJ_LQ_CAP", "2"))

    groups = gen.load_groups(0)
    a0 = gen.load_a0()
    print("groups=%d" % len(groups), flush=True)

    # 1) no_quotes 群を機械的に特定（生成器と同一ゲートで引用収数を再現）
    targets = []  # (gkey, disp, pages)
    for gkey, pages in sorted(groups.items()):
        disp = None
        for spec in pages:
            stem = spec.rsplit("/", 1)[-1][:-3]
            if gen.name_ok(stem):
                disp = stem
                break
        if disp is None:
            disp = sorted(pages, key=len)[0].rsplit("/", 1)[-1][:-3]
        if not gen.name_ok(disp):
            continue
        disp = re.sub(r"[_\-]\d+$", "", disp)
        nq = 0
        for spec in sorted(pages):
            face, _, fn = spec.partition("/")
            if face not in gen.FACES:
                continue
            if not fn.endswith(".md"):
                fn += ".md"
            p = gen.SITE / "content" / "old" / face / fn
            if not p.is_file():
                p = gen.SITE / "content" / face / fn  # 旧面移動前の位置フォールバック
            if not p.is_file():
                continue
            for q, uid, post in gen.parse_quotes(p.read_text(encoding="utf-8", errors="ignore")):
                if uid is None:
                    continue
                if norm(q) in gen.unit_text(gen.canon_unit(uid) or uid):
                    nq += 1
        if nq == 0:
            targets.append((gkey, disp, pages))
    if limit:
        targets = targets[:limit]
    print("no_quotes targets=%d" % len(targets), flush=True)

    # 2) 総称索引（正規化面 → 群キー集合）
    term_map = defaultdict(set)
    surf_count = 0
    for gkey, disp, pages in targets:
        for s in term_surfaces(disp, pages):
            k = norm(s)
            if len(k) < 2:
                continue
            term_map[k].add(gkey)
            surf_count += 1
    terms = sorted(term_map, key=len, reverse=True)
    print("terms=%d (surfaces=%d)" % (len(terms), surf_count), flush=True)
    if not terms:
        print("L0_QUOTES_DONE hit=0", flush=True)
        return

    # 2b) 変形面（長音符除去）: アトゼー⇄アトゼ 型の slug 変異を拾う（YJ_LQ_VARIANT=1）
    variant = os.environ.get("YJ_LQ_VARIANT") == "1"
    vmap = defaultdict(set)
    if variant:
        for t in terms:
            v = t.replace("ー", "")
            if len(v) >= 3 and v != t:
                vmap[v] |= term_map[t]
        vterms = sorted(vmap, key=len, reverse=True)
        vpat = re.compile("|".join(re.escape(t) for t in vterms)) if vterms else None
    else:
        vpat = None

    # 3) 原文スキャン（正規化本文で一致 → 原文 index へ写し文境界拡張）
    pat = re.compile("|".join(re.escape(t) for t in terms))
    hits = defaultdict(list)  # gkey -> [(uid, post, normq)]
    seen = set()
    npost = 0
    for uid, post, body in iter_posts():
        npost += 1
        nb, imap = norm_with_map(body)
        nb2 = idx2 = None
        if vpat is not None:
            chars = []
            idx2 = []
            for j, c in enumerate(nb):
                if c == "ー":
                    continue
                chars.append(c)
                idx2.append(imap[j])
            nb2 = "".join(chars)
        for m in pat.finditer(nb):
            gkeys = term_map.get(m.group(0))
            if not gkeys:
                continue
            term = m.group(0)
            # 単語内部分一致の False hit を弾く（英数語の前後が英数のとき除外）
            if re.fullmatch(r"[a-z0-9]+", term.lower()):
                prev = nb[m.start() - 1] if m.start() > 0 else ""
                nxt = nb[m.end()] if m.end() < len(nb) else ""
                if re.match(r"[a-z0-9]", prev.lower() or " ") or re.match(r"[a-z0-9]", nxt.lower() or " "):
                    continue
            oi = imap[m.start()]
            q = extract_window(body, oi, len(m.group(0)))
            if len(norm(q)) < 12:  # 脈絡なし断片（「【MP】の一つ。」型）を弾く
                continue
            if "http" in q or "<" in q or "](" in q:
                continue
            nq = norm(q)
            for gk in gkeys:
                key = (gk, nq)
                if key in seen:
                    continue
                seen.add(key)
                hits[gk].append((uid, post, nq, q))
        if vpat is not None:
            for m in vpat.finditer(nb2):
                gkeys = vmap.get(m.group(0))
                if not gkeys:
                    continue
                term = m.group(0)
                if re.fullmatch(r"[a-z0-9]+", term.lower()):
                    prev = nb2[m.start() - 1] if m.start() > 0 else ""
                    nxt = nb2[m.end()] if m.end() < len(nb2) else ""
                    if re.match(r"[a-z0-9]", prev.lower() or " ") or re.match(r"[a-z0-9]", nxt.lower() or " "):
                        continue
                oi = idx2[m.start()]
                ln = idx2[m.end() - 1] + 1 - oi
                q = extract_window(body, oi, ln)
                if len(norm(q)) < 12:
                    continue
                if "http" in q or "<" in q or "](" in q:
                    continue
                nq = norm(q)
                for gk in gkeys:
                    key = (gk, nq)
                    if key in seen:
                        continue
                    seen.add(key)
                    hits[gk].append((uid, post, nq, q))
        if npost % 2000 == 0:
            print("scanned posts=%d hit_subjects=%d t=%.0fs" % (npost, len(hits), time.time() - t0), flush=True)

    # 4) 台帳書出し（篇上限・引用上限で切り出し）
    disp_of = {gk: d for gk, d, _ in targets}
    rows = 0
    with OUT.open("w", encoding="utf-8") as f:
        for gk, lst in hits.items():
            byu = defaultdict(list)
            for uid, post, nq, q in lst:
                if len(byu[uid]) >= qcap:
                    continue
                byu[uid].append((post, q))
            units = sorted(byu, key=lambda u: -len(byu[u]))[:ucap]
            for uid in units:
                for post, q in byu[uid][:qcap]:
                    f.write(json.dumps({"subject": gk, "disp": disp_of.get(gk, ""),
                                        "uid": uid, "post": post, "quote": q},
                                       ensure_ascii=False) + "\n")
                    rows += 1
    print("STATS posts=%d subjects_total=%d subjects_hit=%d quotes=%d t=%.0fs" % (
        npost, len(targets), len(hits), rows, time.time() - t0), flush=True)
    print("L0_QUOTES_DONE subjects_hit=%d quotes=%d out=%s" % (len(hits), rows, OUT), flush=True)


if __name__ == "__main__":
    main()
