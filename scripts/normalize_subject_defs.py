#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""normalize_subject_defs.py — 主題ページ「## 定義」の自己開示・過程語りを決定論で正規化。

subj2 major 再生成（捏造抑制 prompt）以降、定義が
「逐語引用が供給されていないため…記述することができません」「原文に…記述は存在しない」
型の自己開示・メタ叙述になる事例が出た。公開面の定義は断定的記述か決定論フォールバックの
どちらかに寄せる（自白・過程語りは公開しない＝usage 自白ゲートの同類）。

- 自白/メタ叙述に該当 → 決定論フォールバック行へ置換
  （「作中 N 篇・M 件の逐語引用で確認される対象。」＝引用節ヘッドの篇数・件数から機械生成）
- 文末メタ節の機械除去は行わない（実測で `*   ` 箇条書きの空白正規化が先行し
  実質の除去と区別できず diff ノイズになるため、self-narration ゲートのみに絞る）

追加専用 run として出力し latest.txt / runs-index を更新する。
env: YJ_NORM_DRY=1 で計画のみ。"""
import json
import os
import re
import shutil
import sys
import time
import unicodedata
from pathlib import Path

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
SP = W / "work" / "yuragi" / "newwiki" / "subject_pages"
DRY = bool(os.environ.get("YJ_NORM_DRY"))

SELF_NARR = [
    r"供給されていない",
    r"定義を記述することができません",
    r"確認できる事実が存在しない",
    r"記述は存在しない",
    r"定義を構成する(する)?逐語引用",
    r"具体的な定義を構成する情報は不足",
    r"情報は不足している",
    r"提示された引用中に含まれていない",
    r"関連する事実が記載されていない",
    r"原文に定義の",
    r"定義を構成する情報は",
    r"十分な情報がない",
]
SELF_RE = re.compile("|".join(SELF_NARR))
META_SENT = re.compile(r"[^。]*?(この記述により|提示された引用|供給された引用|引用のみでは)[^。]*。")


def section_span(txt, header):
    m = re.search(r"## " + header + r"[^\n]*\r?\n(.*?)(?=\r?\n## |\Z)", txt, re.S)
    return (m.start(1), m.end(1)) if m else (None, None)


def fallback_line(txt):
    qs = section_span(txt, "登場の流れ")
    head = txt[qs[0]:qs[0] + 120] if qs[0] is not None else ""
    m = re.search(r"（\s*(\d+)\s*篇[・*]\s*(\d+)\s*引用", head)
    if m:
        return "作中 %s 篇・%s 件の逐語引用で確認される対象。" % (m.group(1), m.group(2))
    return "作中の逐語引用で確認される対象。"


def main():
    lat = (SP / "latest.txt").read_text(encoding="utf-8").strip()
    src = SP / "runs" / lat
    if not src.is_dir():
        print("NORM_SRC_MISSING", lat)
        return 1
    rid = time.strftime("%Y%m%dT%H%M") + "_nf" + unicodedata.normalize(
        "NFKC", str(len(os.listdir(src)) % 997))[:4].zfill(4)
    dst = SP / "runs" / rid
    if not DRY:
        dst.mkdir(parents=True, exist_ok=True)
    n_fb = 0
    n_trim = 0
    pages = 0
    for p in sorted(src.glob("*.md")):
        txt = p.read_text(encoding="utf-8", newline="")
        new = txt
        if p.name != "index.md":
            sp = section_span(txt, "定義")
            if sp[0] is not None:
                body = txt[sp[0]:sp[1]]
                core = body.strip()
                if SELF_RE.search(core):
                    fb = fallback_line(txt)
                    nl = "\r\n" if "\r\n" in body else "\n"
                    new = txt[:sp[0]] + fb + nl + txt[sp[1]:]
                    n_fb += 1
        pages += 1
        if not DRY:
            if p.name == "index.md":
                continue
            (dst / p.name).write_text(new, encoding="utf-8", newline="")
    print("NORM pages=%d fallback=%d meta_trim=%d" % (pages, n_fb, n_trim))
    if DRY:
        print("NORM_DRY run=%s" % rid)
        return 0
    shutil.copy2(src / "index.md", dst / "index.md")
    meta = {
        "run_id": rid,
        "layer": "newwiki/subject_pages",
        "ts": time.time(),
        "tool": "normalize_subject_defs.py",
        "derived_from": {"subject_pages_run": lat},
        "params": {"self_narration_gate": True, "meta_sentence_trim": True},
        "pages_written": pages - 1,
        "defs_fallback": n_fb,
        "defs_meta_trimmed": n_trim,
    }
    (dst / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    (SP / "latest.txt").write_text(rid, encoding="utf-8")
    idxp = W / "work" / "yuragi" / "index" / "runs-index.json"
    if idxp.is_file():
        idx = json.loads(idxp.read_text(encoding="utf-8"))
        idx.setdefault("runs", {})[rid] = {
            "layer": "newwiki/subject_pages", "kind": "regen",
            "path": "newwiki/subject_pages/runs/" + rid,
            "note": "定義の自己開示・過程語りの決定論正規化（フォールバック %d・メタ節除去 %d）" % (n_fb, n_trim)}
        idxp.write_text(json.dumps(idx, ensure_ascii=False, indent=1), encoding="utf-8")
    print("NORM_WRITTEN run=%s pages=%d" % (rid, pages))
    return 0


if __name__ == "__main__":
    sys.exit(main())
