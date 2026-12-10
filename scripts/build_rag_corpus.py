#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""RAG コーパス構築: 原文投稿・解析ページ・監査裁定の三面を検索レコードへ。
出力: work/yuragi/rag/corpus.jsonl（冪等・全再生成）
レコード: {id, kind, text, meta}
 - kind=post: id=<uid>#post<N>, meta.anchor=full/<uid>/pK#post-N（100件分頁）
 - kind=page: id=<rel>, meta.rel/meta.system/meta.world
 - kind=verdict: id=verdict:<n>, meta.rel, text=裁定差異の説明
"""
import json
import re
from pathlib import Path

W = Path(r"C:\Users\d5dx\Downloads\Code\AllusionistWiki_work")
SITE = Path(r"C:\Users\d5dx\Downloads\Code\YuragiWiki")
OUT = W / "work" / "yuragi" / "rag"
OUT.mkdir(parents=True, exist_ok=True)

RAW = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki") / "raw" / "bbs"
L0_RUNS = W / "work" / "yuragi" / "L0" / "runs"
_LATEST = {}


def jl(fp):
    rows = []
    with open(fp, encoding="utf-8") as f:
        for i, ln in enumerate(f):
            ln = ln.strip()
            if not ln or (i == 0 and ln.startswith('{"_meta"')):
                continue
            try:
                rows.append(json.loads(ln))
            except Exception:
                pass
    return rows


def latest_dir():
    if "d" not in _LATEST:
        _LATEST["d"] = (W / "work" / "yuragi" / "L0" / "latest.txt").read_text(encoding="utf-8").strip()
    return _LATEST["d"]


def unit_raw_dir(u):
    src = u.get("source")
    if src == "jbbs":
        return RAW / u["raw_path"].rsplit("/", 1)[0]
    if src == "mixi":
        return RAW / "mixi/373088" / u["title"]
    return RAW / "hatena_flicker"


def posts_records():
    rec = []
    lat = latest_dir()
    for u in jl(L0_RUNS / lat / "units.jsonl"):
        uid = u.get("unit_id")
        d = unit_raw_dir(u)
        fp = d / "structured.jsonl"
        if not fp.is_file():
            continue
        for p in jl(fp):
            n = p.get("post_no")
            body = (p.get("body") or "").strip()
            if not n or not body:
                continue
            pk = (int(n) - 1) // 100 + 1
            rec.append({
                "id": "%s#post%s" % (uid, n),
                "kind": "post",
                "text": body[:2000],
                "meta": {"uid": uid, "n": int(n),
                         "anchor": "full/%s/p%d#post-%s" % (uid, pk, n),
                         "author": (p.get("author") or "")[:60]},
            })
    return rec


def page_records():
    rec = []
    faces = ["entities", "works", "allusion_entities", "topics"]
    for face in faces:
        base = SITE / "content" / face
        if not base.is_dir():
            continue
        for f in base.rglob("*.md"):
            rel = str(f.relative_to(SITE / "content")).replace("\\", "/")
            raw = f.read_text(encoding="utf-8", errors="replace")
            m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
            fm, body = (m.group(1), m.group(2)) if m else ("", raw)
            title = ""
            mt = re.search(r"(?m)^title:\s*['\"]?(.+)$", fm)
            if mt:
                title = mt.group(1).strip().strip("'\"")
            sysm = re.search(r"(?m)^system:\s*['\"]?(.+)$", fm)
            wrm = re.search(r"(?m)^world:\s*['\"]?(.+)$", fm)
            body = re.sub(r"\[\[[^\]]+\]\]", " ", body)
            body = re.sub(r"[#>*`_]{1,}", " ", body)
            body = re.sub(r"\s+", " ", body).strip()
            if not body and not title:
                continue
            rec.append({
                "id": rel,
                "kind": "page",
                "text": (title + "\n" + body)[:1500],
                "meta": {"rel": rel, "face": face,
                         "system": sysm.group(1).strip().strip("'\"") if sysm else "",
                         "world": wrm.group(1).strip().strip("'\"") if wrm else ""},
            })
    return rec


def verdict_records():
    rec = []
    n = 0
    for fname in ["system_verdicts.json", "audit_verdicts.json", "fine_verdicts.json"]:
        fp = W / "work" / "yuragi" / fname
        if not fp.is_file():
            continue
        v = json.loads(fp.read_text(encoding="utf-8"))
        for rel, val in v.items():
            if isinstance(val, dict):
                txt = "監査裁定: ページ %s の分類を「%s」から「%s」へ是正（原因: %s・出典: %s）" % (
                    rel, val.get("was", ""), val.get("now", ""),
                    val.get("cause", ""), val.get("src", ""))
            else:
                txt = "確定裁定: ページ %s の正しい分類は「%s」" % (rel, val)
            n += 1
            rec.append({"id": "verdict:%d:%s" % (n, rel), "kind": "verdict",
                        "text": txt[:600], "meta": {"rel": rel, "ledger": fname}})
    return rec


def main():
    out = []
    pr = posts_records()
    print("posts:", len(pr))
    out += pr
    pg = page_records()
    print("pages:", len(pg))
    out += pg
    vr = verdict_records()
    print("verdicts:", len(vr))
    out += vr
    fp = OUT / "corpus.jsonl"
    with open(fp, "w", encoding="utf-8") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("WROTE", fp, len(out))


if __name__ == "__main__":
    main()
