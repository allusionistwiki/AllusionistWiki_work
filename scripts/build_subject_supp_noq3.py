#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""build_subject_supp_noq3.py — noq run (20261213T0047_5ea6) のうち latest run に不在の 3 頁を
latest 全頁と同一に同梱した追加専用 run を作り latest.txt を差替える。
publish_newwiki_subjects.py は latest run の *.md のみを content/subjects へ配るため、
run 不在ページはこうして供給面へ載せる（追加専用・旧 run 無改変）。"""
import json, sys, time, shutil
from pathlib import Path

sys.path.insert(0, r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/scripts")
from cn_gate import find_cn

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
SP = W / "work/yuragi/newwiki/subject_pages"
RUNS = SP / "runs"
LATEST = (SP / "latest.txt").read_text(encoding="utf-8").strip()
SRC_NOQ = RUNS / "20261213T0047_5ea6"
SRC_LATEST = RUNS / LATEST
rid = time.strftime("%Y%m%dT%H%M") + "_supp3"
DST = RUNS / rid

def fm_ok(txt):
    import yaml
    if not txt.startswith("---"):
        return False
    i = txt.find("\n---", 3)
    if i < 0:
        return False
    try:
        yaml.safe_load(txt[3:i]); return True
    except Exception:
        return False

pages = list(SRC_LATEST.glob("*.md"))
# Windows FS 大小文字非依存: stem 照合は casefold 必須（大文字変異が既に供給済みだと
# write_text が hardlink を突き破って旧 run を無音に改変する — 20261217 実測事故）
_latest_cf = {p.stem.casefold() for p in pages}
missing = [p for p in SRC_NOQ.glob("*.md")
           if p.stem.casefold() not in _latest_cf]
_collide = [p for p in SRC_NOQ.glob("*.md")
            if p.stem.casefold() in _latest_cf and p.stem not in {q.stem for q in pages}]
if _collide:
    print("CASE_COLLIDE (casefold 済み・供給対象外):", [p.name for p in _collide])
print("latest pages:", len(pages), "missing:", len(missing),
      [p.name for p in missing])
if len(missing) == 0:
    print("NOOP already covered"); sys.exit(0)

if DST.exists():
    shutil.rmtree(DST)  # 中断 run の残骸を掃除して再走（追加専用 run 作成前のみ）
DST.mkdir(parents=True)
copied = 0
for p in pages:
    try:
        DST.joinpath(p.name).hardlink_to(p)
    except OSError:
        shutil.copy2(p, DST / p.name)
    copied += 1
bad = []
for p in missing:
    txt = p.read_text(encoding="utf-8")
    cn, warn = find_cn(txt)
    if cn:
        bad.append((p.name, cn)); continue
    if "<!--" in txt or "-->" in txt:
        bad.append((p.name, "HTML_COMMENT")); continue
    if not fm_ok(txt):
        bad.append((p.name, "FM")); continue
    (DST / p.name).write_text(txt, encoding="utf-8")
    copied += 1
if bad:
    print("GATE_REJECT", bad)
    shutil.rmtree(DST)
    sys.exit(1)

run_json = {
    "run_id": rid,
    "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
    "derived_from": [LATEST, "20261213T0047_5ea6"],
    "tool": "build_subject_supp_noq3.py",
    "params": {"mode": "latest_plus_missing", "missing_added": [p.name for p in missing]},
    "stats": {"pages": copied},
}
(DST / "run.json").write_text(json.dumps(run_json, ensure_ascii=False, indent=2), encoding="utf-8")

(SP / "latest.txt").write_text(rid + "\n", encoding="utf-8")

# runs-index 更新
IDX = W / "work/yuragi/index/runs-index.json"
if IDX.exists():
    idx = json.loads(IDX.read_text(encoding="utf-8"))
    sec = idx.get("newwiki_subject_pages")
    key = None
    for k in idx.keys():
        if isinstance(idx[k], dict) and LATEST in idx[k]:
            key = k; break
    if key is not None:
        idx[key][rid] = {"path": f"newwiki/subject_pages/runs/{rid}",
                         "pages": copied,
                         "derived_from": [LATEST, "20261213T0047_5ea6"]}
        IDX.write_text(json.dumps(idx, ensure_ascii=False, indent=1), encoding="utf-8")
        print("runs-index updated under", key)
print("RUN", rid, "pages", copied, "latest.txt ->", rid)
