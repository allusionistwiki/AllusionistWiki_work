#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""build_subject_defs_supplement_full.py — 全面収束 supplement（恒久レーン・v147 型）。

publish_newwiki_subjects.py は latest run の *.md のみを content/subjects へ配るため、
site 面に居残り latest run 不在の主題ページは定義が更新されない。本レーンは
  latest run 全頁 + site content/subjects 不在頁（site 面本文の逐語引用から決定論定義をその場で組立て同梱）
で単一供給 run を作り latest.txt を差替える（build_subject_defs_supplement.py の一般形）。
定義組立は build_subject_defs_deterministic の決定論関数そのまま（LLM 不使用）。
run.json 同梱・latest.txt / index/runs-index.json 更新。YJ_SUPPF_DRY=1 で dry。"""
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_subject_defs_deterministic import def_span, build_def, MAX_QUOTES  # noqa: E402
from cn_gate import find_cn  # noqa: E402

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
SP = W / "work" / "yuragi" / "newwiki" / "subject_pages"
DRY = bool(os.environ.get("YJ_SUPPF_DRY"))


def main():
    lat = (SP / "latest.txt").read_text(encoding="utf-8").strip()
    src = SP / "runs" / lat
    if not src.is_dir():
        print("SUPPF_SRC_MISSING", lat)
        return 1
    rid = os.environ.get("YJ_SUPPF_RUN") or (time.strftime("%Y%m%dT%H%M") + "_" +
                                            hashlib.md5((lat + str(time.time())).encode()).hexdigest()[:4])
    dst = SP / "runs" / rid
    run_stems = {p.stem for p in src.glob("*.md")}
    site_dir = SITE / "content" / "subjects"
    missing = [p for p in site_dir.glob("*.md")
               if p.stem not in run_stems and p.stem != "index"]
    copied = 0
    added = 0
    skipped = []
    if not DRY:
        dst.mkdir(parents=True, exist_ok=True)
        for p in src.glob("*.md"):
            shutil.copy2(p, dst / p.name)
            copied += 1
    for page in sorted(missing, key=lambda p: p.stem):
        txt = page.read_text(encoding="utf-8", newline="")
        s, e = def_span(txt)
        if s is None:
            skipped.append((page.stem, "NO_DEF_SECTION"))
            continue
        new = build_def(txt, stem=page.stem)
        nl = "\r\n" if "\r\n" in txt[s:e] else "\n"
        out = txt[:s] + new + nl + txt[e:]
        if out.count("<!--") != out.count("-->"):
            out = out.replace("<!--", "").replace("-->", "")
        cn = find_cn(out)[0]
        if cn:
            skipped.append((page.stem, "CN:" + str(cn)[:40]))
            continue
        if not DRY:
            (dst / page.name).write_text(out, encoding="utf-8", newline="")
        added += 1
    print("SUPPF_BASE=%d SITE_MISSING=%d ADDED=%d SKIPPED=%d" % (len(run_stems), len(missing), added, len(skipped)))
    for s in skipped[:12]:
        print("  SKIP", s[0], s[1])
    if DRY:
        print("SUPPF_DRY run=%s" % rid)
        return 0
    idx = src / "index.md"
    if idx.is_file():
        shutil.copy2(idx, dst / "index.md")
    meta = {
        "run_id": rid,
        "layer": "newwiki/subject_pages",
        "ts": time.time(),
        "tool": "build_subject_defs_supplement_full.py",
        "derived_from": {
            "subject_pages_run": lat,
            "site_face": str(SITE / "content" / "subjects"),
        },
        "params": {"scope": "full: latest run + site 不在頁の決定論定義組立", "max_quotes": MAX_QUOTES},
        "base_pages": len(run_stems),
        "defs_built": added,
        "skipped": len(skipped),
    }
    (dst / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    (SP / "latest.txt").write_text(rid, encoding="utf-8")
    idxp = W / "work" / "yuragi" / "index" / "runs-index.json"
    if idxp.is_file():
        idx = json.loads(idxp.read_text(encoding="utf-8"))
        bucket = idx.setdefault("runs", {})
        bucket[rid] = {"layer": "newwiki/subject_pages", "kind": "regen",
                       "path": "newwiki/subject_pages/runs/" + rid,
                       "note": "全面収束 supplement（latest 全頁 + site 不在頁の決定論定義）"}
        idxp.write_text(json.dumps(idx, ensure_ascii=False, indent=1), encoding="utf-8")
    print("SUPPF_WRITTEN run=%s pages=%d" % (rid, len(list(dst.glob("*.md")))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
