#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""build_subject_defs_supplement.py — subj2 major 再定義のうち run 不在ページ（40 件）の収束 run。

data/subj2_rebuild_done.jsonl の再生成定義を、subject_pages latest run に存在しない
スラグについて site content/subjects/<slug>.md の「## 定義」節を置換して新 run（追加専用）へ同梱する。
publish_newwiki_subjects.py は latest run の *.md のみを content/subjects へ配るので、
run 不在ページの新定義はこうして供給面へ載せる。
run.json 同梱・latest.txt / index/runs-index.json 更新。"""
import hashlib
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cn_gate import find_cn  # noqa: E402

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
SP = W / "work" / "yuragi" / "newwiki" / "subject_pages"
AUD = os.environ.get("YJ_SUPP_AUDIT", "subj2")
DONE = W / "data" / ("%s_rebuild_done.jsonl" % AUD)
DRY = bool(os.environ.get("YJ_SUPP_DRY"))


def load_done():
    out = {}
    for line in DONE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            x = json.loads(line)
        except Exception:
            continue
        slug = str(x.get("slug", "")).strip()
        d = str(x.get("def", "")).strip()
        if slug and d:
            out[slug] = d
    return out


def patch_def(txt: str, new_def: str) -> str:
    m = re.search(r"## 定義[ \t]*\r?\n", txt)
    if not m:
        return txt
    start = m.end()
    n = re.search(r"\r?\n## ", txt[start:])
    end = start + (n.start() if n else len(txt) - start)
    tail = txt[end:]
    nl = "\r\n" if "\r\n" in txt[:start] else "\n"
    body = new_def.strip() + nl
    return txt[:start] + body + tail


def main():
    lat = (SP / "latest.txt").read_text(encoding="utf-8").strip()
    src = SP / "runs" / lat
    if not src.is_dir():
        print("SUPP_SRC_MISSING", lat)
        return 1
    done = load_done()
    run_stems = {p.stem for p in src.glob("*.md")}
    todo = {s: d for s, d in done.items() if s not in run_stems}
    print("SUPP_DONE=%d IN_RUN=%d TODO=%d" % (len(done), len(done) - len(todo), len(todo)))
    rid = time.strftime("%Y%m%dT%H%M") + "_" + hashlib.md5(
        (lat + str(len(todo))).encode()).hexdigest()[:4]
    dst = SP / "runs" / rid
    applied = 0
    skipped = []
    if not DRY:
        dst.mkdir(parents=True, exist_ok=True)
        for p in src.glob("*.md"):
            shutil.copy2(p, dst / p.name)
    for slug, d in sorted(todo.items()):
        cn = find_cn(d)[0]
        if cn:
            skipped.append((slug, "CN:" + str(cn)[:40]))
            continue
        page = SITE / "content" / "subjects" / (slug + ".md")
        if not page.is_file():
            skipped.append((slug, "SITE_PAGE_MISSING"))
            continue
        txt = page.read_text(encoding="utf-8", newline="")
        new = patch_def(txt, d)
        if new == txt:
            skipped.append((slug, "NO_DEF_SECTION"))
            continue
        if not DRY:
            (dst / page.name).write_text(new, encoding="utf-8", newline="")
        applied += 1
    print("SUPP_APPLIED=%d SKIPPED=%d" % (applied, len(skipped)))
    for s in skipped[:12]:
        print("  SKIP", s[0], s[1])
    if DRY:
        print("SUPP_DRY run=%s" % rid)
        return 0
    meta = {
        "run_id": rid,
        "layer": "newwiki/subject_pages",
        "ts": time.time(),
        "tool": "build_subject_defs_supplement.py",
        "derived_from": {
            "subject_pages_run": lat,
            "audit": AUD,
            "list": "data/%s_rebuild_done.jsonl" % AUD,
        },
        "params": {"scope": "%s majors missing from latest run" % AUD},
        "base_pages": len(run_stems),
        "defs_patched": applied,
        "skipped": len(skipped),
    }
    (dst / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                  encoding="utf-8")
    (SP / "latest.txt").write_text(rid, encoding="utf-8")
    idxp = W / "work" / "yuragi" / "index" / "runs-index.json"
    if idxp.is_file():
        idx = json.loads(idxp.read_text(encoding="utf-8"))
        bucket = idx.setdefault("runs", {})
        bucket[rid] = {"layer": "newwiki/subject_pages", "kind": "regen",
                       "path": "newwiki/subject_pages/runs/" + rid,
                       "note": "%s major 再定義のうち latest run 不在頁の定義補充（site 面由来）" % AUD}
        idxp.write_text(json.dumps(idx, ensure_ascii=False, indent=1), encoding="utf-8")
    print("SUPP_WRITTEN run=%s pages=%d" % (rid, len(list(dst.glob("*.md")))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
