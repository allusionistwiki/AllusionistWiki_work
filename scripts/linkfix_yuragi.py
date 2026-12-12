#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""standalone linkfix: YuragiWiki 解析面の壊リンクを remap/テキスト化で 0 に収束。
publish 末尾の linkfix 網と同ロジック（供給再生成後の site 実ファイルに対する収束作業）。"""
import re
import sys
import unicodedata as ud
from pathlib import Path

CONTENT = Path("C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
import os
DRY = os.environ.get("LINKFIX_DRY", "") == "1"      # LINKFIX_DRY=1 → 書かず件数のみ（監査専用）

# 2026-12-12 段階C 対応: old 面は content/old/<face>/ へ移動済み。旧 prefix のリンクは
# old/ 側へ書き換える（prefix alias）。new 面 subjects/ も解析面なので走査対象に必須。
# 原文バイト一致検証を持つ面（full/free/units/old/works）は編集対象外＝壊リンク監査スコープ外。
ALIAS = {"entities": "old/entities", "allusion_entities": "old/allusion_entities",
         "topics": "old/topics", "works": "old/works"}
RAW_PREFIX = ("full/", "free/", "units/", "old/works/")

def gen_face(rel):
    p = rel.replace("\\", "/")
    if "/" not in p:
        return True          # root 直下の index/guide/stats 等は編集対象
    return not p.startswith(RAW_PREFIX)

def build():
    # 索引は再帰的に全面を拾う（content/old/** の旧面も索引に載せる）。キーは content からの相対ディレクトリ。
    folders = {".": {}}
    for q in CONTENT.rglob("*.md"):
        rel = q.relative_to(CONTENT)
        fld = "/".join(rel.parts[:-1])
        if not fld:
            fld = "."
        folders.setdefault(fld, {})[q.stem] = q
    # グリフ変異ペア検出（ハミング距離1の CJK 1字差 stem 組）
    all_stems = [s for mp in folders.values() for s in mp]
    variant = {}
    by_key = {}
    for s in all_stems:
        k0 = ud.normalize("NFKC", s).lower()
        kk = k0.replace("_", "")
        by_key.setdefault((len(k0), kk[:2] + kk[-2:]), []).append(s)
    for grp in by_key.values():
        for i in range(len(grp)):
            for j in range(i + 1, len(grp)):
                a, b = grp[i], grp[j]
                na, nb = ud.normalize("NFKC", a).lower(), ud.normalize("NFKC", b).lower()
                if len(na) != len(nb):
                    continue
                diff = [(x, y) for x, y in zip(na, nb) if x != y]
                if len(diff) == 1 and all(ord(x) > 0x2000 for x, y in diff):
                    x, y = diff[0]
                    cx = sum(1 for s2 in all_stems if x in ud.normalize("NFKC", s2).lower())
                    cy = sum(1 for s2 in all_stems if y in ud.normalize("NFKC", s2).lower())
                    if cx >= cy:
                        variant[y] = x
                    else:
                        variant[x] = y
    def nk(s):
        s = ud.normalize("NFKC", s)
        for vc, vt in variant.items():
            if vc in s:
                s = s.replace(vc, vt)
        for ch in ("・", "：", ":", "/", "?", "!", "　", "\\", "＆", "＃", "％", "_", "ー"):
            s = s.replace(ch, "")
        return s.lower()
    idx = {f: {nk(k): k for k in d} for f, d in folders.items()}
    # 面なし（bare）リンクは Quartz が basename で解決するので、索引側も面横断の一意索引を持つ。
    glob_idx = {}
    dup = set()
    for f, d in idx.items():
        for k, stem in d.items():
            if k in glob_idx and glob_idx[k][1] != stem:
                dup.add(k)
            glob_idx.setdefault(k, (f, stem))
    for k in dup:
        glob_idx.pop(k, None)      # 曖昧な basename は張らない（Quartz の曖昧解決と同じ判定）
    topics_term = {}
    for tdir in ("topics", "old/topics"):
        for tp in (CONTENT / tdir).glob("*.md"):
            if tp.name == "index.md":
                continue
            tt = tp.read_text(encoding="utf-8", errors="replace")
            mt = re.search(r'term:\s*"?([^"\n]+?)"?\s*$', tt, re.M)
            if mt:
                topics_term.setdefault(nk(mt.group(1).strip()), tp.stem)
    topics_stems = set()
    for key in ("topics", "old/topics"):
        topics_stems |= set(folders.get(key, {}))
    return folders, idx, nk, topics_term, topics_stems, glob_idx

def main():
    folders, idx, nk, topics_term, topics_stems, glob_idx = build()
    fixed = textified = 0
    TALLY = {"face_missing": 0, "topics": 0, "crossface": 0, "bare": 0, "rel": 0}
    # 全生成面を再帰的に走査（new 面 subjects/ と old/ 配下の旧面を含む）。原文面はスコープ外。
    targets = [p for p in CONTENT.rglob("*.md")
               if gen_face(str(p.relative_to(CONTENT)))]
    for p in targets:
        t = p.read_text(encoding="utf-8", errors="replace")
        if "[[" not in t:
            continue
        def rep(mo):
            nonlocal fixed, textified
            if mo.group(2).startswith("#"):
                return mo.group(0)
            tgt = mo.group(2).split("#")[0].strip()
            pipe = mo.group(3) or ""
            segs = [s for s in tgt.split("/") if s]
            base = segs[-1] if segs else ""
            if not segs:
                return mo.group(0)
            # 相対リンク（../index 型の導線）は実体解決で判定する:
            # 対象ファイル（.md / ディレクトリ index）が実在すればそのまま保持。
            # （旧実装は folder 索引に無いという理由だけで textify し、
            #   subjects 面 9,915 件の主題索引導線を無音に殺していた。）
            if "." in segs[:-1] or ".." in segs[:-1] or tgt.startswith("./") or tgt.startswith("../"):
                rp = (p.parent / tgt).resolve()
                if rp.exists() or (rp.with_suffix(".md")).exists() or (rp / "index.md").exists():
                    return mo.group(0)
                textified += 1
                TALLY["rel"] += 1
                return pipe[1:] if pipe else base
            # 面 prefix はディレクトリパスそのもの（full/YJ-T026/p6 の入れ子に対応するため
            # 最終 segment 以外をすべて folder キーとする）。旧面は old/ へ alias 追従。
            fld0 = "/".join(segs[:-1]) if len(segs) > 1 else "."
            if fld0 != "." and segs[0] in ALIAS:
                fld0 = "/".join([ALIAS[segs[0]]] + segs[1:-1])
            fld = ALIAS.get(fld0, fld0)          # 旧面 prefix は old/ 配下へ追従
            dmap = folders.get(fld)
            if dmap is None:
                # 面そのものが存在しない（退役/未生成）→ リンクを落とさず表示テキスト化
                textified += 1
                TALLY["face_missing"] += 1
                if os.environ.get("LINKFIX_DEBUG", "") == "1" and TALLY["face_missing"] <= 25:
                    print(f"TEXTIFY-FACEFACE face={p.relative_to(CONTENT)} fld={fld} target={tgt}")
                return pipe[1:] if pipe else base
            if base in dmap:
                return mo.group(0)
            lk = nk(base)
            ik = idx.get(fld, {}).get(lk)
            if ik is None and lk:
                cand = [k for k in idx.get(fld, {}) if lk in k]
                if len(cand) == 1:
                    ik = idx[fld][cand[0]]
                elif not cand and len(lk) >= 4:
                    pref = lk[: len(lk) - 1]
                    cand = [k for k in idx.get(fld, {}) if k.startswith(pref)]
                    if len(cand) == 1:
                        ik = idx[fld][cand[0]]
            if ik:
                fixed += 1
                pfx = "" if fld == "." else fld + "/"
                return f"{mo.group(1)}{pfx}{ik}{pipe}]]"
            if fld == ".":
                # 面なしリンク: 実在 stem の一意一致が正（Quartz の basename 解決と同判定）。
                ghit = glob_idx.get(lk)
                if ghit:
                    fixed += 1
                    gf, gst = ghit
                    gp = "" if gf == "." else gf + "/"
                    return f"{mo.group(1)}{gp}{gst}{pipe}]]"
                tk = topics_term.get(lk)
                if tk:
                    fixed += 1
                    tpre = "old/topics" if "old/topics" in folders and tk in folders.get("old/topics", {}) else "topics"
                    return f"{mo.group(1)}{tpre}/{tk}{pipe}]]" if pipe else f"{mo.group(1)}{tpre}/{tk}|{base}]]"
                textified += 1
                TALLY["bare"] += 1
                if os.environ.get("LINKFIX_DEBUG", "") == "1" and TALLY["bare"] <= 25:
                    print(f"TEXTIFY-BARE face={p.relative_to(CONTENT)} target={tgt} lk={lk}")
                return pipe[1:] if pipe else base
            if fld != ".":
                if fld in ("topics", "old/topics"):
                    tk0 = topics_term.get(lk)
                    if tk0:
                        fixed += 1
                        tpre = "old/topics" if fld == "old/topics" else "topics"
                        return f"{mo.group(1)}{tpre}/{tk0}{pipe}]]"
                    # topics 表記ゆれゲート: lk が stem の部分逐次（グリフ変異許容）で一意一致なら remap
                    def _is_sub(a, b):
                        it = iter(b)
                        return all(c in it for c in a)
                    _tsl = [k for k in topics_stems
                            if len(k) >= len(lk) and len(k) - len(lk) <= 3 and _is_sub(lk, k)]
                    if len(_tsl) == 1:
                        fixed += 1
                        tpre = "old/topics" if fld == "old/topics" else "topics"
                        return f"{mo.group(1)}{tpre}/{_tsl[0]}{pipe}]]"
                    textified += 1
                    TALLY["topics"] += 1
                    return pipe[1:] if pipe else base
                lk2 = lk
                for f2, d2 in idx.items():
                    if f2 == fld:
                        continue
                    ik2 = d2.get(lk2)
                    if ik2 is None and lk2:
                        cd2 = [k for k in d2 if lk2 in k]
                        if len(cd2) == 1:
                            ik2 = cd2[0]
                    if ik2:
                        fixed += 1
                        pfx2 = "" if f2 == "." else f2 + "/"
                        return f"{mo.group(1)}{pfx2}{ik2}{pipe}]]"
                textified += 1
                TALLY["crossface"] += 1
                if os.environ.get("LINKFIX_DEBUG", "") == "1" and TALLY["crossface"] <= 25:
                    print(f"TEXTIFY face={p.relative_to(CONTENT)} target={tgt}")
                return pipe[1:] if pipe else base
            return mo.group(0)
        t2 = re.sub(r"(\[\[)([^\]|]+)(\|[^\]]*)?\]\]", rep, t)
        if t2 != t:
            if DRY:
                continue
            p.write_text(t2, encoding="utf-8", newline="\n")
    print(f"[linkfix-standalone] remapped={fixed} textified={textified} dry={DRY} targets={len(targets)} tally={TALLY}")


    # 2026-11-23 恒久安全網: 書き出し後の改行正規化（CRLF・単独 CR → LF）
    # Quartz の block HTML comment 内で \r\r\n が入ると html プロセッサが null.data で落ちる
    nlfix = 0
    for pn in CONTENT.rglob("*.md"):
        b = pn.read_bytes()
        if b"\r" in b:
            pn.write_bytes(b.replace(b"\r\n", b"\n").replace(b"\r", b"\n"))
            nlfix += 1
    print(f"[nlfix-standalone] crlf_normalized={nlfix}")


if __name__ == "__main__":
    main()
