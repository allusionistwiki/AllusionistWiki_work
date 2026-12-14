#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""rebuild_subject_defs.py — subj2 major 199 主題定義 再生成レーン（捏造抑制）。

入力: work/yuragi/newwiki/subj2_rebuild.txt（subjects/<slug> 199 件）
      + audit_subj2_read_*.json の major cause/fix（監査注記として prompt に注入）
足場: YuragiWiki content/subjects/<slug>.md の逐語引用（build 時 L0 逐語照合通過済み）のみを事実源とする。
LLM: 定義地の文を書直し（兄弟名義の物語を主題へ帰属させるな・外部知識禁止・日本語のみ）。
ゲート: 长度 40..200 / CN(find_cn 正準) / メタ自白 regex 禁止 / 「」は供給引用の逐語一致のみ / markup 禁止。
チェックポイント: data/subj2_rebuild_done.jsonl（resume: 既存 slug スキップ）。
--apply: 新 run 組立 = latest run を hardlink コピー + 199 定義置換 + latest.txt 更新（追加専用）。
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cn_gate import find_cn  # noqa: E402
from build_yuragi_l1_gen import call_llm  # noqa: E402

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
SUBJ = SITE / "content" / "subjects"
AUD = os.environ.get("YJ_RSD_AUDIT", "subj2")  # 監査接頭（audit_<AUD>_read_N.json / <AUD>_rebuild.txt）
LISTF = W / "work" / "yuragi" / "newwiki" / ("%s_rebuild.txt" % AUD)
OUTROOT = W / "work" / "yuragi" / "newwiki" / "subject_pages"
DONE = W / "data" / ("%s_rebuild_done.jsonl" % AUD)
BATCH = int(os.environ.get("YJ_RSD_BATCH", "6"))
LIMIT = int(os.environ.get("YJ_RSD_LIMIT", "0"))

CONFESSION = re.compile(r"原文に.{0,18}明示.{0,10}ない|記載はない|記載がない|記載なし|想起|思わせる|明示的.{0,8}ない")
QRE = re.compile(r"「((?:[^「」]|「[^」]*」)+)」")
ANCH = re.compile(r"\[([A-Za-z0-9\-]+):(\d+)\]")


def norm(s):
    s = unicodedata.normalize("NFKC", s)
    return re.sub(r"[\s\u3000]+", "", s)


def jl(p: Path):
    out = []
    if not p.is_file():
        return out
    for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
        ln = ln.strip()
        if not ln:
            continue
        try:
            r = json.loads(ln)
        except Exception:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def load_fixes():
    fx = {}
    for i in range(1, 6):
        p = W / "work" / "yuragi" / "newwiki" / ("audit_%s_read_%d.json" % (AUD, i))
        if not p.is_file():
            continue
        try:
            arr = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(arr, list):
            continue
        for r in arr:
            if isinstance(r, dict) and r.get("verdict") == "major":
                slug = (r.get("page") or "").strip().split("/")[-1]
                if slug:
                    fx.setdefault(slug, []).append("%s:%s" % (r.get("cause", ""), r.get("fix", "")))
    return fx


def parse_page(slug):
    p = SUBJ / (slug + ".md")
    if not p.is_file():
        return None
    md = p.read_text(encoding="utf-8", errors="replace")
    fm = md[:600]
    m = re.search(r'title:\s*"(.*?)"', fm)
    title = m.group(1) if m else slug
    am = re.search(r'aliases:\s*\[(.*?)\]', fm)
    aliases = re.findall(r'"(.*?)"', am.group(1)) if am else []
    quotes = []
    seen = set()
    for line in md.splitlines():
        if not line.strip().startswith(">"):
            continue
        an = ANCH.search(line)
        for q in QRE.findall(line):
            k = norm(q)
            if k in seen:
                continue
            seen.add(k)
            quotes.append((q, ("%s:%s" % (an.group(1), an.group(2))) if an else ""))
    return {"slug": slug, "title": title, "aliases": aliases, "quotes": quotes}


def gate_def(d, supply):
    d = d.strip().replace("\r", "").replace("\n", "")
    if not (40 <= len(d) <= 200):
        return "len"
    if find_cn(d)[0]:
        return "cn"
    if CONFESSION.search(d):
        return "confess"
    for q in QRE.findall(d):
        if norm(q) not in supply:
            return "quote_new"
    if re.search(r"[#*`]|\[\[|\]\(|\r?\n", d):
        return "markup"
    return ""


def build_prompt(items):
    parts = []
    for i, it in enumerate(items, 1):
        sup = it["quotes"][:12]
        lines = "\n".join("- (%s)「%s」" % (a, q) for q, a in sup)
        parts.append("ページ%d: 主題=%s 別名=%s\n監査注記(原文に不在と指摘された記述。新定義に絶対含めるな): %s\n逐語引用(計%d件・供給は以下に限定):\n%s" % (
            i, it["title"], "、".join(it["aliases"][:8]) or "なし",
            it.get("fixes") or "なし", len(it["quotes"]), lines))
    body = "\n\n".join(parts)
    return (
        "あなたは Wiki 編集者です。以下の主題ページの「定義」地の文だけを、逐語引用に確認できる事実で書き直してください。\n"
        "規則(厳守):\n"
        "- 各ページの「逐語引用」に原文で確認できる事実だけを許容する。新しい事実の追加・外部知識の帰属・引用の新造は禁止。\n"
        "- 定義は主題そのもの(主題名と別名)について書く。引用の主体が主題名・別名に無い兄弟名義のときは、その物語を主題の出来事として帰属させず、集団全体に共通する事実だけを書く。\n"
        "- 日本語のみ(簡体字と JIS 圏外文字の出力禁止)。メタ発言(原文に明示がない 等)禁止。見出し・引用括弧「」・記号マークなしの平文で書く。\n"
        "- 1 ページあたり 60〜140 字。\n"
        "出力は JSON のみ(前置きの散文は不要): {\"1\":\"定義1\",\"2\":\"定義2\"}\n\n" + body)


def parse_rows(text, n):
    i = text.find("{")
    if i < 0:
        return {}
    s = text[i:]
    obj = None
    try:
        obj = json.loads(s)
    except Exception:
        s2 = re.sub(r",\s*}", "}", s)
        for close in ("}", "}}", "}}}"):
            try:
                obj = json.loads(s2 + close)
                break
            except Exception:
                obj = None
    if not isinstance(obj, dict):
        return {}
    out = {}
    for k, v in obj.items():
        ks = re.sub(r"\D", "", str(k))
        if ks.isdigit() and isinstance(v, str):
            k2 = int(ks)
            if 1 <= k2 <= n:
                out[k2] = v.strip()
    return out


def run_lane():
    fixes = load_fixes()
    slugs = []
    for ln in LISTF.read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if not ln:
            continue
        slugs.append(ln.split("/")[-1])
    done = set()
    for r in jl(DONE):
        if r.get("slug"):
            done.add(r["slug"])
    todo = [s for s in slugs if s not in done]
    if LIMIT:
        todo = todo[:LIMIT]
    print("TODO=%d done=%d total=%d" % (len(todo), len(done), len(slugs)), flush=True)
    k = 0
    while k < len(todo):
        chunk = todo[k:k + BATCH]
        k += BATCH
        items = []
        for s in chunk:
            it = parse_page(s)
            if it is None:
                with open(DONE, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"slug": s, "def": "作中の逐語引用で確認される対象。", "note": "page_missing_fallback"}, ensure_ascii=False) + "\n")
                continue
            it["fixes"] = "；".join(fixes.get(s, [])[:3])
            items.append(it)
        if not items:
            continue
        ok = {}
        for attempt in range(3):
            resp = call_llm(build_prompt(items), max_tokens=2600)
            rows = parse_rows(resp, len(items))
            for i, it in enumerate(items, 1):
                if i not in rows:
                    continue
                supply = {norm(q) for q, _ in it["quotes"]}
                if gate_def(rows[i], supply) == "":
                    ok[i] = rows[i]
            if len(ok) == len(items):
                break
            time.sleep(2)
        for i, it in enumerate(items, 1):
            if i in ok:
                continue
            for attempt in range(2):
                resp = call_llm(build_prompt([it]), max_tokens=900)
                rows = parse_rows(resp, 1)
                d = rows.get(1, "")
                supply = {norm(q) for q, _ in it["quotes"]}
                if d and gate_def(d, supply) == "":
                    ok[i] = d
                    break
        with open(DONE, "a", encoding="utf-8") as f:
            for i, it in enumerate(items, 1):
                if i in ok:
                    rec = {"slug": it["slug"], "def": ok[i].strip().replace("\r", "").replace("\n", "")}
                else:
                    nq = len(it["quotes"])
                    np_ = len({a.split(":")[0] for _, a in it["quotes"] if a})
                    rec = {"slug": it["slug"], "def": "作中 %d 篇・%d 件の逐語引用で確認される対象。" % (max(np_, 1), nq), "note": "fallback"}
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print("BATCH_OK %d/%d ok=%d" % (min(k, len(todo)), len(todo), len(ok)), flush=True)
        time.sleep(2)
    print("SUBJ_DEF_LANEDONE", flush=True)


def apply_run():
    latest = (OUTROOT / "latest.txt").read_text(encoding="utf-8").strip()
    src = OUTROOT / "runs" / latest
    defs = {}
    for r in jl(DONE):
        if r.get("slug") and r.get("def"):
            defs[r["slug"]] = r["def"]
    ts = time.strftime("%Y%m%dT%H%M")
    hid = hashlib.sha1((";".join(sorted(defs))).encode()).hexdigest()[:4]
    newid = "%s_%s" % (ts, hid)
    dst = OUTROOT / "runs" / newid
    dst.mkdir(parents=True)
    nlink = 0
    for f in src.iterdir():
        if f.is_file():
            os.link(str(f), str(dst / f.name))
            nlink += 1
    npatch = 0
    for slug, d in defs.items():
        fp = dst / (slug + ".md")
        if not fp.is_file():
            continue
        md = fp.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"(## 定義\r?\n\r?\n)(.*?)(\r?\n## )", md, flags=re.S)
        if not m:
            continue
        new = md[:m.start(2)] + d + md[m.end(2):]
        os.unlink(str(fp))
        fp.write_text(new, encoding="utf-8", newline="")
        npatch += 1
    run = {"run_id": newid, "layer": "newwiki/subject_pages", "ts": time.time(),
           "tool": "rebuild_subject_defs.py",
           "derived_from": {"subject_pages_run": latest, "audit": AUD, "list": "%s_rebuild.txt" % AUD},
           "params": {"batch": BATCH},
           "pages_copied": nlink, "defs_replaced": npatch}
    (dst / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUTROOT / "latest.txt").write_text(newid, encoding="utf-8")
    print("APPLY_DONE run=%s copied=%d patched=%d" % (newid, nlink, npatch), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    if a.apply:
        apply_run()
    else:
        run_lane()
