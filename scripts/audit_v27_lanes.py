#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""audit_v27_lanes.py — system 軸 層化監査の実読レーン（ver 汎用・resume 対応）。

入力: work/yuragi/system_index/audit_sheet_<VER>_<lane>.md（build_system_audit_sheet.py 産出）
出力: work/yuragi/system_index/audit_<VER>_read_<lane>.json（100 件 1 ファイル・追記→再書込み）
  行 = {"id","page","verdict":"ok|major"[,"cause","fix"]}
YJ_RAG=1 で対象ページの原文出現 top-2 を証拠注入（監査シート生成同様、必ず RAG 付きで運用）。
Strata 直列 1 本: 1 プロセス 1 レーンで逐列。usage: python scripts/audit_v27_lanes.py --lane 1 [--ver v27]
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_yuragi_l1_gen import call_llm  # noqa: E402
from post_context import page_context  # noqa: E402

BASE = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi")
SITE = Path("C:/Users/d5dx/Downloads/Code/YuragiWiki")
OUT = BASE / "system_index"
SM = OUT / "system_map.json"
WORLDS = ["キュトス世界", "言語魔術世界", "現代系", "メタ・コミュニティ", "横断・普遍"]
L1S = ["物語・文学", "メタ・創作活動", "人物", "神格・信仰", "地理・場所", "種族・生物", "組織・勢力",
       "技・武具", "魔術・科学の仕組み", "言語・文字", "概念・思想", "生活・文化", "世界観・宇宙論",
       "現象・出来事", "劇中文献", "劇中作品文", "物品・道具", "実世界参照・生活", "実世界参照・社会",
       "実世界参照・ゲーム", "実世界参照・芸能", "実世界参照・科学", "実世界参照・神話",
       "実世界参照・歴史・人物", "実世界参照・文学", "実世界参照・言語", "実世界参照・地理",
       "実世界参照・ブランド"]
SEQ_RE = re.compile(r"同系\d|^\d+$|第\d+$|\(\d+\)$")
PROMPT_HEAD = (
    "あなたは『ゆらぎの神話』百科の system 軸（主体系ツリー）監査裁定者です。"
    "対象ページ CURRENT の配置が正しいか判定し、JSON 1 行だけを出力してください（説明文不要）。\n"
    '形式: {"id":"001","verdict":"ok"} または {"id":"001","verdict":"major","cause":"world|leafsubject|type|meta","fix":"L1/L2/L3"}\n'
    "基準（恒久規則）:\n"
    "1. 世界 L2 は公開 world: frontmatter が最優先（frontmatter があればそれに一致させる）。\n"
    "   frontmatter が無い作中主体ページは最多参照（2 件以上）の主要篇の世界へ一致させる。"
    "作者の設定文・販促・告知・雑談・創作実況・劇中作品/劇中文献は メタ・創作活動/メタ・コミュニティ。\n"
    "2. L1 はページ主体で決める（人物 / 神格・信仰 / 組織・勢力 / 種族・生物 / 地理・場所 / 物品・道具 / "
    "技・武具 / 魔術・科学の仕組み / 概念・思想 / 生活・文化 / 世界観・宇宙論 / 現象・出来事 / "
    "劇中文献 / 物語・文学 / 実世界参照-* ）。タイトルが 教団/騎士団/連合/共和国/国家/聖社 で終わる"
    "作中主体は 組織・勢力。\n"
    "3. L3 葉名は 2〜12 字の日本語の主体集団名。連番（同系N・(N)・第N）・雑多・汎単一般名詞は不可。"
    "既存の適切な葉名があれば再使用する（新規作成は最後の手段）。\n"
    "4. 表示型・索引・名称未定のメタ記事は cause=meta。\n"
    "5. 現行配置で問題がなければ verdict=ok。原文証拠（search evidence）がある場合はそれを根拠とし、"
    "推測で世界を決めない。\n対象:\n")


def load_sheet(ver, lane):
    f = OUT / ("audit_sheet_%s_%d.md" % (ver, lane))
    if not f.is_file():
        return []
    txt = f.read_text(encoding="utf-8", errors="ignore")
    blocks = re.split(r"^## ", txt, flags=re.M)[1:]
    items = []
    for b in blocks:
        m = re.match(r"(\d{3})\s+(\S+)", b)
        if not m:
            continue
        lines = b.splitlines()
        sysm = re.search(r"system:\s*(\S+)", b)
        typm = re.search(r"type=([^\r\n]+)", b)
        body = "\n".join(lines[2:])[:260]
        items.append({
            "id": m.group(1),
            "page": m.group(2),
            "system": sysm.group(1) if sysm else "",
            "type": (typm.group(1).strip() if typm else ""),
            "body": body,
        })
    return items


def leaf_names(l1):
    try:
        sm = json.loads(SM.read_text(encoding="utf-8"))
    except Exception:
        return []
    from collections import Counter
    c = Counter()
    for page, path in sm.items():
        p = str(path).split("/")
        if len(p) == 3 and p[0] == l1:
            c[p[2]] += 1
    return [n for n, _ in c.most_common(40)]


def rag_evidence(text):
    if os.environ.get("YJ_RAG") != "1":
        return ""
    try:
        from yuragi_rag import RagIndex
        idx = rag_evidence.__dict__.setdefault("idx", RagIndex.load())
        ev = idx.query(text[:220], kind="post", k=2)
    except Exception:
        return ""
    out = []
    for h in ev:
        out.append("- 原文出現 [%0.3f] %s :: %s" % (
            h.get("sim", 0), str(h.get("anchor", h.get("id", ""))).replace("full/", ""), h.get("text", "")[:120]))
    return "\n".join(out)


def parse_row(txt, rid):
    i = txt.find("{")
    if i < 0:
        return None
    try:
        d, _ = json.JSONDecoder().raw_decode(txt[i:])
    except Exception:
        return None
    if not isinstance(d, dict) or str(d.get("id", "")).zfill(3) != rid:
        return None
    v = str(d.get("verdict", "")).lower()
    if v not in ("ok", "major"):
        return None
    row = {"id": rid, "verdict": v}
    if v == "major":
        fix = str(d.get("fix", "")).strip()
        cause = str(d.get("cause", "leafsubject")).strip()
        if cause not in ("world", "leafsubject", "type", "meta", "domain"):
            cause = "leafsubject"
        parts = fix.split("/")
        if len(parts) == 3:
            l1, l2, l3 = [p.strip() for p in parts]
            if l1 not in L1S:
                return None
            if l2 not in WORLDS:
                return None
            if not (2 <= len(l3) <= 12) or SEQ_RE.search(l3):
                return None
            row["cause"] = cause
            row["fix"] = "%s/%s/%s" % (l1, l2, l3)
        elif cause == "meta" and len(parts) == 1:
            # meta 裁定は葉パスを要求しない（モデルは fix:"meta"/"L2" を返す実測）。
            # 旧ゲートは len(parts)!=3 で major ごと judge_fail に潰し major 率を隠した（v30 実測 probe id=361）
            row["cause"] = "meta"
            row["fix"] = "META"
        else:
            return None
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lane", type=int, required=True)
    ap.add_argument("--ver", default="v27")
    ap.add_argument("--max", type=int, default=0)
    a = ap.parse_args()
    items = load_sheet(a.ver, a.lane)
    outp = OUT / ("audit_%s_read_%d.json" % (a.ver, a.lane))
    done = set()
    rows = []
    if outp.is_file():
        try:
            rows = json.loads(outp.read_text(encoding="utf-8"))
            done = {r["id"] for r in rows}
        except Exception:
            rows, done = [], set()
    todo = [it for it in items if it["id"] not in done]
    if a.max:
        todo = todo[:a.max]
    print("lane %d sheet items=%d todo=%d" % (a.lane, len(items), len(todo)), flush=True)
    rag_flag = "RAG=1" if os.environ.get("YJ_RAG") == "1" else "RAG=off"
    print("lane %d %s" % (a.lane, rag_flag), flush=True)
    for i, it in enumerate(todo):
        l1cur = it["system"].split("/")[0] if it["system"] else ""
        prompt = PROMPT_HEAD
        prompt += "id=%s page=%s\n現行 system=%s 現行 type=%s\n" % (it["id"], it["page"], it["system"], it["type"])
        ln = leaf_names(l1cur)
        if ln:
            prompt += "既存葉名（%s 系・使用順）: %s\n" % (l1cur, "、".join(ln[:25]))
        prompt += "本文(%d字): %s\n" % (len(it["body"]), it["body"])
        if os.environ.get("YJ_CTX") == "1":
            ctx = ""
            try:
                _pf = SITE / "content" / it["page"]
                if not _pf.is_file():
                    _pf_old = SITE / "content" / "old" / it["page"]
                    if _pf_old.is_file():
                        _pf = _pf_old
                s = _pf.read_text(encoding="utf-8", errors="ignore")
                ctx = page_context(s, span=10, per_post=110, max_anchors=1) or ""
            except Exception:
                ctx = ""
            if ctx:
                prompt += "原文スレッド文脈（前後10投稿）:\n" + ctx + "\n"
        ev = rag_evidence(it["page"].rsplit("/", 1)[-1][:-3] + " " + it["body"][:200])
        if ev:
            prompt += "検索証拠:\n" + ev + "\n"
        row = None
        for attempt in range(4):
            try:
                txt = call_llm(prompt, max_tokens=420)
                row = parse_row(txt, it["id"])
            except Exception as e:
                row = None
                print("ERR", it["id"], repr(e)[:70], flush=True)
            if row:
                break
            time.sleep(5 * (2 ** attempt))
        if row is None:
            row = {"id": it["id"], "verdict": "judge_fail"}
            print("FAIL", it["id"], flush=True)
        row["page"] = it["page"]
        rows.append(row)
        outp.write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
        if (i + 1) % 10 == 0:
            print("lane %d progress %d/%d" % (a.lane, i + 1, len(todo)), flush=True)
        time.sleep(1)
    n_ok = sum(1 for r in rows if r["verdict"] == "ok")
    n_maj = sum(1 for r in rows if r["verdict"] == "major")
    print("=== AUDIT_LANE_DONE lane=%d total=%d ok=%d major=%d ===" % (a.lane, len(rows), n_ok, n_maj), flush=True)


if __name__ == "__main__":
    main()
