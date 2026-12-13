#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""publish_newwiki_subjects.py — 段階C 公開: 主題面配置 + old 面アーカイブ化。
- subject_pages latest run の *.md を YuragiWiki content/subjects/ へ配置（index.md 同梱）。
- old 3 面（entities/works/allusion_entities/topics）は content/old/ へ mv（git 追跡で履歴保持）、
  各旧面にリダイレクト先は付けない（旧 URL は /old/ 配下で生きる）。旧面の index 導線は現状維持。
- 公開ゲート: frontmatter YAML（title 文字列）・CN（地の文）・アンカー存在は生成側で検証済みのため再実行しない。
env: YJ_NW_DRY=1 で配置計画のみ。
"""
import re
import shutil
import sys
import time
from pathlib import Path

W = Path(r"C:\Users\d5dx\Downloads\Code\AllusionistWiki_work")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
SP = W / "work" / "yuragi" / "newwiki" / "subject_pages"
DRY = bool(__import__("os").environ.get("YJ_NW_DRY"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from normalize_subject_defs import SELF_RE, section_span, fallback_line  # noqa: E402


def main():
    lat = (SP / "latest.txt").read_text(encoding="utf-8").strip()
    rundir = SP / "runs" / lat
    files = [p for p in rundir.glob("*.md") if p.name != "index.md"]
    dest = SITE / "content" / "subjects"
    dest.mkdir(exist_ok=True)
    n_copy = 0
    n_gate = 0
    for p in files:
        if DRY:
            n_copy += 1
            continue
        txt = p.read_text(encoding="utf-8", newline="")
        sp = section_span(txt, "定義")
        if sp[0] is not None:
            core = txt[sp[0]:sp[1]].strip()
            if SELF_RE.search(core):
                nl = "\r\n" if "\r\n" in txt[sp[0]:sp[1]] else "\n"
                txt = txt[:sp[0]] + fallback_line(txt) + nl + txt[sp[1]:]
                n_gate += 1
        (dest / p.name).write_text(txt, encoding="utf-8", newline="")
        n_copy += 1
    if not DRY:
        shutil.copy2(rundir / "index.md", dest / "index.md")
    # old 面アーカイブ化
    old_dir = SITE / "content" / "old"
    moved = []
    for face in ["entities", "works", "allusion_entities", "topics"]:
        src = SITE / "content" / face
        if not src.is_dir():
            continue
        dst = old_dir / face
        if DRY:
            moved.append((face, "plan"))
            continue
        dst.mkdir(parents=True, exist_ok=True)
        for p in src.glob("*.md"):
            shutil.move(str(p), str(dst / p.name))
        moved.append((face, "moved"))
    print("NEWWIKI_PUB run=%s subjects=%d moved=%s defgate=%d dry=%s ts=%s" % (
        lat, n_copy, moved, n_gate, DRY, time.time()), flush=True)


if __name__ == "__main__":
    main()
