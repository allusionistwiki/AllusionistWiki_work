#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""build_newwiki_subject_pages.py — 段階B: 主題ページ（dossiers）決定論生成（new PLAN B）。

入力:
  - 主題クラスタ台帳 work/yuragi/newwiki/subject_clusters/<face>/b*.json（段階A 産出）
  - A0 価値判定台帳 work/yuragi/newwiki/allusion_value/ae.jsonl（keep/merge/drop）
  - site 面ページ（現行 entities/works/allusion_entities の記述・引用）
  - L0 原文（structured.jsonl）での逐語検証＋投稿アンカー
出力: work/yuragi/newwiki/subject_pages/runs/<run_id>/*.md + index.md + run.json（追加専用）
ページ構成（PLAN 準拠）: 定義 / 登場の流れ（逐語引用＋post アンカー）/ 由来・実世界参照 / 系譜リンク
LLM 不使用（決定論組立）。ゲート: 引用逐語検証（NFKC）・frontmatter YAML 安全化・title プレースホルダ・主題名 2..12字・CN（地の文）。
env: YJ_SP_LIMIT=対象群上限 / YJ_SP_SEED="face/file.md,face/file.md"（単独群のドライラン）
"""
import json
import os
import re
import sys
import time
import hashlib
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cn_gate import find_cn, jp_fix  # noqa: E402

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
L0 = W / "work" / "yuragi" / "L0"
SC = W / "work" / "yuragi" / "newwiki" / "subject_clusters"
A0LEDGER = W / "work" / "yuragi" / "newwiki" / "allusion_value" / "ae.jsonl"
FLOWLEDGER = W / "work" / "yuragi" / "newwiki" / "allusion_value" / "flow.jsonl"
OUTROOT = W / "work" / "yuragi" / "newwiki" / "subject_pages"
L0QLEDGER = OUTROOT / "l0_quotes.jsonl"  # extract_newwiki_l0_quotes.py 産出（no_quotes 群の原文検索引用）
SHORTLEDGER = W / "data" / "short_names.jsonl"  # shorten_subject_names.py 産出（LLM 略称裁定・gkey→表示名）
_SHORT = {}  # main() で load_short_names() により設定（gkey → LLM 裁定表示名）

FACES = ["entities", "works", "allusion_entities"]
SITE_BASE = "https://allusionistwiki.github.io/YuragiWiki"
SEQ_RE = re.compile(r"同系\d|^\d+$|第\d+$|\(\d+\)$")
QUOTE_RE = re.compile(r"「((?:[^「」]|「[^」]*」)+)」")

_UNIT_INDEX = None
_UNIT_TEXT = {}
_L0Q = None  # main() で load_l0_quotes() により設定（group key → 引用 list）


def jl(p: Path):
    out = []
    if not p.is_file():
        return out
    for ln in p.read_bytes().decode("utf-8", "replace").splitlines():
        if not ln.strip():
            continue
        try:
            r = json.loads(ln)
        except Exception:
            continue
        if isinstance(r, dict) and r.get("_meta"):
            continue
        out.append(r)
    return out


def strip_cmt(s: str) -> str:
    """BBS 原文由来の素の html コメントマーカーを引用から機械除去（恒久ゲート①）。
    未閉じ `-->` は micromark で以後全文をコメント化 → Quartz CI esbuild deadlock（実測 CI 49590575052）。"""
    return s.replace("<!--", "").replace("-->", "")


def norm(s: str) -> str:
    return re.sub(r"[\s\u3000,、,・]+", "", unicodedata.normalize("NFKC", s))


def unit_index():
    global _UNIT_INDEX
    if _UNIT_INDEX is None:
        lat = (L0 / "latest.txt").read_text(encoding="utf-8").strip()
        by_id, by_num = {}, {}
        for u in jl(L0 / "runs" / lat / "units.jsonl"):
            uid = u["unit_id"]
            by_id[uid] = u
            m = re.search(r"/(\d+)/", u.get("url", "") or "")
            if m:
                by_num[int(m.group(1))] = uid
            m2 = re.search(r"/(\d+)_", u.get("raw_path", "") or "")
            if m2:
                by_num[int(m2.group(1))] = uid
        _UNIT_INDEX = (by_id, by_num, lat)
    return _UNIT_INDEX


def canon_unit(tok: str):
    by_id, by_num, _ = unit_index()
    t = tok.strip()
    if t in by_id:
        return t
    m = re.match(r"^YJ-T0*(\d+)$", t)
    if m:
        cand = "YJ-T%03d" % int(m.group(1))
        return cand if cand in by_id else None
    m = re.match(r"^YJ-(\d+)$", t)
    if m:
        return by_num.get(int(m.group(1)))
    return None


def unit_text(uid: str):
    by_id, _, lat = unit_index()
    if uid in _UNIT_TEXT:
        return _UNIT_TEXT[uid]
    u = by_id.get(uid)
    txt = ""
    if u:
        if u["source"] == "jbbs":
            d = SITE / "raw" / "bbs" / u["raw_path"].rsplit("/", 1)[0]
        elif u["source"] == "mixi":
            d = SITE / "raw" / "bbs" / "mixi/373088" / u["title"]
        else:
            d = SITE / "raw" / "bbs" / "hatena_flicker"
        parts = [x.get("body", "") for x in jl(d / "structured.jsonl")]
        txt = norm("\n".join(parts))
    _UNIT_TEXT[uid] = txt
    return txt


def fm_get(k, s):
    m = re.search(r'^%s: "?([^"\n]+)' % k, s, re.M)
    return m.group(1).strip() if m else ""


def yq(s: str) -> str:
    s = re.sub(r"[\r\n]+", " ", str(s))
    s = s.replace('"', "'")
    return '"%s"' % s


def slug(s: str) -> str:
    t = re.sub(r"[^\w]+", "_", s, flags=re.U).strip("_")
    if not t:
        t = "a" + hashlib.sha1(s.encode()).hexdigest()[:8]
    return t[:60]


def name_ok(n: str) -> bool:
    n = n.strip()
    if not (2 <= len(n) <= 12):
        return False
    if SEQ_RE.search(n):
        return False
    if re.fullmatch(r"[\W_]+", n):
        return False
    if find_cn(n)[0]:
        return False
    return True


def parse_quotes(md: str):
    """面ページの引用行 → [(quote, uid, post)]（ref 文字列から正規化）。"""
    out = []
    for ln in md.splitlines():
        if not ln.startswith(">"):
            continue
        mq = QUOTE_RE.search(ln)
        if not mq:
            continue
        q = mq.group(1).strip()
        if len(q) < 4:
            continue
        uid = post = None
        mr = re.search(r"(YJ-[A-Za-z0-9-]+)[^0-9]{0,3}(\d+)", ln)
        if mr:
            uid = canon_unit(mr.group(1))
            post = int(mr.group(2))
        if uid is None:
            mw = re.search(r"\[\[full/([^|\]]+)", ln)
            if mw:
                uid = canon_unit(mw.group(1))
        out.append((q, uid, post))
    return out


def desc_lines(md: str, limit=6):
    body = re.sub(r"^---.*?---", "", md, count=1, flags=re.S)
    # LLM 概要セクションは定義源から恒久除外（subj1 監査 500 件で major 36.3%＝
    # fabricate 145/quote_mismatch 26 の主発生源。概要は引用逐語に束縛されない）
    body = re.sub(r"^## 概要.*?(?=^## |\Z)", "", body, flags=re.S | re.M)
    keep = []
    for ln in body.splitlines():
        t = ln.strip()
        if not t or t.startswith("#") or t.startswith(">") or t.startswith("---"):
            continue
        if t.startswith("[") and "](" in t:
            continue
        if t.startswith(("- ", "・", "初出", "最終言及", "初出:", "※")):
            continue
        if t.startswith("→") or t.startswith("出典:") or t.startswith("※"):
            continue
        if t.startswith("分類:") or t.startswith("出典:"):
            continue
        if re.match(r"^\*\*\d+\*\*", t):  # works 面の投稿ヘッダ行（**205** 名前 日付）は定義不是
            continue
        if "この投稿へのリンク" in t or t.startswith("**"):
            continue
        if len(t) < 8:
            continue
        keep.append(t)
        if len(keep) >= limit:
            break
    return keep


def load_a0():
    v = {}
    for r in jl(A0LEDGER):
        v[r["page"].rsplit("/", 1)[-1]] = r
    for r in jl(FLOWLEDGER):  # A1 最終値で上書き（last-wins）
        fn = r["page"].rsplit("/", 1)[-1]
        if fn in v and r.get("final") in ("keep", "merge", "drop"):
            v[fn] = dict(v[fn], verdict=r["final"])
    return v


def stem_of(rel: str) -> str:
    return rel.rsplit("/", 1)[-1][:-3]


def load_final():
    """最終判定 map（last-wins: A0 ae.jsonl → A1 flow.jsonl）。merge の note は対象主題名。
    キーは面共通のファイル名（例 "007.md"）。"""
    fin = {}
    for r in jl(A0LEDGER):
        fin[r["page"].rsplit("/", 1)[-1]] = {"v": r.get("verdict"), "t": r.get("target") or r.get("note", "")}
    for r in jl(FLOWLEDGER):
        v = r.get("final")
        if v in ("keep", "merge", "drop"):
            fin[r["page"].rsplit("/", 1)[-1]] = {"v": v, "t": r.get("note", "")}
    return fin


def load_groups(limit):
    """主題群 = subjects.jsonl（段階A v2 台帳）∪ 面全ページ（単独群）∪ 旧 b*.json。
    正規化 stem で群統合、A0/A1 drop は除外、merge は対象主題群へ由来行として吸収。"""
    groups = {}
    for face in FACES:
        for bf in sorted((SC / face).glob("b*.json")):
            try:
                d = json.loads(bf.read_text(encoding="utf-8"))
            except Exception:
                continue
            for g in d.get("groups", []):
                nm = norm(g.get("subject", ""))
                if not nm:
                    continue
                groups.setdefault(nm, set()).update(g.get("pages", []))
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    normroot = {}

    def add(rel):
        union(rel, rel)
        k = norm(stem_of(rel))
        if k in normroot:
            union(rel, normroot[k])
        normroot[k] = find(rel)

    for rec in jl(SC / "subjects.jsonl"):
        for g in rec.get("groups", []):
            gs = [x for x in g if isinstance(x, str) and x.endswith(".md")]
            for x in gs:
                add(x)
            for x in gs[1:]:
                union(gs[0], x)
    for face in FACES:
        # 旧面は content/old/ へ移動済み（publish_newwiki_subjects.py と同一配置）
        for p in sorted((SITE / "content" / "old" / face).glob("*.md")):
            add(face + "/" + p.name)
    comp = defaultdict(set)
    for x in list(parent):
        comp[find(x)].add(x)
    fin = load_final()
    for root in list(comp):
        comp[root] = {m for m in comp[root] if fin.get(stem_of(m) + ".md", {}).get("v") != "drop"}
    bynorm = {}
    for root, ms in comp.items():
        for m in ms:
            bynorm.setdefault(norm(stem_of(m)), root)
    n_absorb = n_orphan = 0
    for root, ms in list(comp.items()):
        for m in list(ms):
            if fin.get(stem_of(m) + ".md", {}).get("v") == "merge":
                t = fin[stem_of(m) + ".md"].get("t", "")
                tr = bynorm.get(norm(t)) if t else None
                ms.discard(m)
                if tr is not None and tr != root:
                    comp[tr].add(m)
                    n_absorb += 1
                else:
                    n_orphan += 1
    print("subjects overlay: pages=%d comps=%d absorbed=%d orphan_merge=%d" % (
        len(parent), len(comp), n_absorb, n_orphan), flush=True)
    for root, ms in comp.items():
        if not ms:
            continue
        key = norm(stem_of(sorted(ms)[0]))
        groups.setdefault(key, set()).update(ms)
    if limit:
        keys = sorted(groups, key=lambda k: (-len(groups[k]), k))[:limit]
        groups = {k: groups[k] for k in keys}
    return groups


def post_anchor(uid, post):
    if not uid or not post:
        return ""
    page = (int(post) - 1) // 100 + 1
    return "%s/full/%s/p%d#post-%d" % (SITE_BASE, uid, page, int(post))


def build_subject(subject, pages, a0, stats, gkey=None):
    members = []
    for spec in sorted(pages):
        face, _, fn = spec.partition("/")
        if face not in FACES:
            continue
        if not fn.endswith(".md"):
            fn += ".md"
        p = SITE / "content" / "old" / face / fn
        if not p.is_file():
            p = SITE / "content" / face / fn  # 旧面が移動前の位置に残っている場合のフォールバック
        if not p.is_file():
            stats["missing_page"] += 1
            continue
        members.append((face, p))
    if not members:
        stats["no_members"] += 1
        return None
    seen = set()
    flow = defaultdict(list)  # uid -> [(post, quote)]
    for face, p in members:
        md = p.read_text(encoding="utf-8", errors="ignore")
        for q, uid, post in parse_quotes(md):
            if uid is None:
                stats["quote_unref"] += 1
                continue
            nq = norm(q)
            if nq not in unit_text(uid):
                stats["quote_unverified"] += 1
                continue
            key = (uid, nq)
            if key in seen:
                stats["quote_dedup"] += 1
                continue
            seen.add(key)
            flow[uid].append((post if post else 0, q))
    # L0 検索レーン（extract_newwiki_l0_quotes.py）回収引用を同一逐語ゲートで供給
    if gkey and _L0Q:
        for uid, post, q in _L0Q.get(gkey, []):
            cu = canon_unit(uid) or uid
            nq2 = norm(q)
            if nq2 not in unit_text(cu):
                stats["quote_unverified"] += 1
                continue
            key2 = (cu, nq2)
            if key2 in seen:
                stats["quote_dedup"] += 1
                continue
            seen.add(key2)
            flow[cu].append((post, q))
    total_q = sum(len(v) for v in flow.values())
    if total_q == 0:
        stats["no_quotes"] += 1
        return None
    # 定義 = 最大引用数の_members の記述行（CN 正規化）。
    # subj1 監査収束: grounded prose（使用状況記述行）を最優先で選び、
    # 概要除去後に記述行が無い面は決定論 fallback 行で定義を埋める。
    def _prov(m):
        md = m[1].read_text(encoding="utf-8", errors="ignore")
        return (len(desc_lines(md, 99)), sum(1 for v in flow.values() for _ in parse_quotes(md)))
    prim = max(members, key=_prov)
    prim_md = prim[1].read_text(encoding="utf-8", errors="ignore")
    def_txt = []
    seen_def = set()
    for x in desc_lines(prim_md, 5):
        x = jp_fix(x)
        k = norm(x)[:20]
        if k in seen_def:
            stats["def_dedup"] += 1
            continue
        seen_def.add(k)
        def_txt.append(x)
    if not def_txt:
        def_txt = ["作中 %d 篇・%d 件の逐語引用で確認される対象。" % (len(flow), total_q)]
        stats["def_fallback"] += 1
    # 由来 = allusion メンバの keep/merge 判定
    ylai = []
    for face, p in members:
        if face != "allusion_entities":
            continue
        rec = a0.get(p.name, {})
        v = rec.get("verdict")
        md = p.read_text(encoding="utf-8", errors="ignore")
        title = fm_get("title", md[:600]) or p.stem
        if v == "drop":
            stats["a0_drop_skip"] += 1
            continue
        d = desc_lines(md, 1)
        line = "- 実在参照 **%s**%s" % (title, ("：%s" % jp_fix(d[0])) if d else "")
        if v == "merge":
            line += "（A0: 単独頁不要 → 本主題の由来行へ統合）"
        ylai.append(jp_fix(line))
    # 軸（majority 決定論）
    worlds, leaves = Counter(), Counter()
    aliases = []
    for face, p in members:
        md = p.read_text(encoding="utf-8", errors="ignore")[:900]
        w = fm_get("world", md)
        sy = fm_get("system", md)
        tt = fm_get("title", md) or p.stem
        if w:
            worlds[w] += 1
        if sy:
            leaves[sy] += 1
        if tt and norm(tt) != norm(subject):
            # alias はそのまま HTML ファイル名になる（AliasRedirects）: Windows FS 禁止文字を除去
            tt = tt.replace("<", "").replace(">", "").replace(":", "：").replace("|", "｜").replace("?", "？").replace("*", "＊").replace("/", "／").replace("\\", "＼").replace('"', "”")
            aliases.append(tt)
    world = worlds.most_common(1)[0][0] if worlds else "横断・普遍"
    leaf = leaves.most_common(1)[0][0] if leaves else ""
    units_sorted = sorted(flow, key=lambda u: -len(flow[u]))
    fm = ["---"]
    fm.append("title: %s" % yq(subject))
    # alias は AliasRedirects がそのまま <alias>.html に emit する。連結・超長 alias は
    # FS basename 上限超えの ultra-long filename を生む（CI Full build ENAMETOOLONG 実測）。
    # 個別 alias 列表・バイト長上限 180（alias+".html" ≤ 200）・最大 12 件に制限する。
    al = []
    for tt in dict.fromkeys(aliases):
        tt = tt.strip()
        if not tt or norm(tt) == norm(subject):
            continue
        if len(tt.encode("utf-8")) > 180:
            continue
        al.append(tt)
        if len(al) >= 12:
            break
    if al:
        fm.append("aliases: [%s]" % ", ".join(yq(t) for t in al))
    fm.append("world: %s" % yq(world))
    if leaf:
        fm.append("system: %s" % yq(leaf))
    fm.append("units: %d" % len(flow))
    fm.append("quotes: %d" % total_q)
    fm.append("sources: %s" % yq(" ".join("%s/%s" % (f, p.stem) for f, p in members)[:600]))
    fm.append("---")
    L = [fm[0:]]
    lines = [
        "",
        "# %s" % subject,
        "",
        "## 定義",
        "",
    ]
    lines += def_txt + [""]
    lines += [
        "## 登場の流れ（原文引用・逐語＋投稿アンカー）",
        "",
        "（%d 篇・%d 引用。引用は L0 原文への逐語照合を通過したものだけ。）" % (len(flow), total_q),
        "",
    ]
    for uid in units_sorted:
        lines.append("### %s" % uid)
        lines.append("")
        for post, q in sorted(flow[uid]):
            anc = post_anchor(uid, post)
            lab = "%s:%s" % (uid, post) if post else uid
            if anc:
                lines.append("> 「%s」 ([%s](%s))" % (strip_cmt(q), lab, anc))
            else:
                lines.append("> 「%s」 %s" % (strip_cmt(q), lab))
        lines.append("")
    if ylai:
        lines += ["## 由来・実世界参照", ""] + ylai + [""]
    lines += [
        "## 系譜リンク",
        "",
        "- 旧面ページ: " + " ／ ".join("[[%s/%s|%s]]" % (f, p.stem, p.stem) for f, p in members[:12]),
        "- 主題索引: [[../index|主題索引]]",
        "",
        "---",
        "生成: 決定論組立（段階B・台帳 = 主題クラスタ × A0 価値判定 × L0 逐語照合）。",
    ]
    txt = "\n".join(lines)
    cn_hits, _ = find_cn(txt, allow_in_quotes=True)
    if cn_hits:
        txt = jp_fix(txt)
        stats["cn_fixed"] += 1
    sl = slug(subject)
    fmtext = "\n".join(fm)
    return sl, fmtext + "\n" + txt + "\n", {"units": len(flow), "quotes": total_q}


def load_l0_quotes():
    """no_quotes 群回収レーンの台帳（group norm key → [(uid, post, quote)]）。"""
    q = defaultdict(list)
    for r in jl(L0QLEDGER):
        k = r.get("subject")
        if k and r.get("uid") and r.get("quote"):
            q[k].append((r["uid"], int(r.get("post") or 0), r["quote"]))
    return q


def short_name(n: str):
    """12 字超主題名の機械的略称導出（括弧注記・装飾のみ除去、語の切り出しはしない）。"""
    t = str(n).strip()
    t = re.sub(r"[（(].*?[)）]", "", t)
    t = t.replace("【", "").replace("】", "").replace("「", "").replace("」", "")
    t = re.sub(r"^[\s・・~〜※＊*＋+]+", "", t)
    t = re.sub(r"[_\-]\d+$", "", t).strip()
    return t


def load_short_names():
    m = {}
    for r in jl(SHORTLEDGER):
        nm = str(r.get("name", "")).strip()
        if r.get("subject") and name_ok(nm):
            m[r["subject"]] = nm
    return m


def main():
    global _L0Q, _SHORT
    _L0Q = load_l0_quotes()
    _SHORT = load_short_names()
    print("l0_quotes ledger subjects=%d" % len(_L0Q), flush=True)
    limit = int(os.environ.get("YJ_SP_LIMIT", "0"))
    seed = os.environ.get("YJ_SP_SEED", "")
    groups = {}
    if seed:
        for spec in seed.split(","):
            spec = spec.strip()
            stem = spec.rsplit("/", 1)[-1][:-3]
            groups[norm(stem)] = {spec}
    else:
        groups = load_groups(limit)
    if not groups:
        print("SUBJECT_CLUSTERS 未生成（段階A 完走後に実行）。groups=0", flush=True)
        print("SUBJECT_PAGES_DONE groups=0", flush=True)
        return
    a0 = load_a0()
    stats = Counter()
    ts = time.strftime("%Y%m%dT%H%M")
    run_id = "%s_%s" % (ts, hashlib.sha1(str(time.time()).encode()).hexdigest()[:4])
    rundir = OUTROOT / "runs" / run_id
    rundir.mkdir(parents=True, exist_ok=True)
    index_rows = []
    written = 0
    for subject, pages in sorted(groups.items()):
        disp = None
        # 恒久（name_support レーン 2026-12-17）: LLM 裁定名（short_names.jsonl）は
        # 群に逐語サポートされた名前なので name_ok 成員 stem より優先する。
        # 旧実装は name_ok 失敗群にしか適用せず、引用遊離名（実測 2,790 群）が
        # 無音でそのまま残った（subj8 fabricate 108 の構造因）。
        if subject in _SHORT and name_ok(_SHORT[subject]):
            disp = _SHORT[subject]
            stats["short_name_llm"] += 1
        else:
            for spec in pages:
                stem = spec.rsplit("/", 1)[-1][:-3]
                if name_ok(stem):
                    disp = stem
                    break
        if disp is None:
            disp = sorted(pages, key=len)[0].rsplit("/", 1)[-1][:-3]
        if not name_ok(disp):
            cand = None
            for spec in pages:
                sn = short_name(spec.rsplit("/", 1)[-1][:-3])
                if name_ok(sn):
                    cand = sn
                    break
            if cand is None and name_ok(short_name(disp)):
                cand = short_name(disp)
            if cand:
                disp = cand
                stats["short_name_recover"] += 1
            elif subject in _SHORT:
                disp = _SHORT[subject]
                stats["short_name_llm"] += 1
            else:
                stats["subject_name_reject"] += 1
                continue
        disp = re.sub(r"[_\-]\d+$", "", disp)  # 表示 title からファイルサニタイズ接尾を除去（slug 一意性は衝突ガードで担保）
        res = build_subject(disp, pages, a0, stats, gkey=subject)
        if not res:
            continue
        sl, txt, m = res
        base = sl
        n = 2
        while (rundir / (sl + ".md")).exists():
            sl = base + "_" + str(n)
            n += 1
        (rundir / (sl + ".md")).write_text(txt, encoding="utf-8")
        index_rows.append((m["units"], m["quotes"], disp, sl))
        written += 1
        if written % 50 == 0:
            print("written %d ..." % written, flush=True)
    index_rows.sort(key=lambda r: (-r[0], -r[1]))
    il = ["---", "title: %s" % yq("主題索引（段階B 生成）"), "count: %d" % written, "run: %s" % run_id, "---", "",
          "# 主題索引（段階B・生成 %d 主題）" % written, ""]
    for units, quotes, disp, sl in index_rows:
        il.append("- [%s](./%s.md) — %d 篇 / %d 引用" % (disp, sl, units, quotes))
    (rundir / "index.md").write_text("\n".join(il) + "\n", encoding="utf-8")
    runjson = {
        "run_id": run_id,
        "layer": "newwiki/subject_pages",
        "ts": time.time(),
        "tool": "build_newwiki_subject_pages.py",
        "derived_from": {
            "subject_clusters": str(SC),
            "allusion_value_ledger": str(A0LEDGER),
            "L0_run": unit_index()[2],
        },
        "params": {"limit": limit, "seed": bool(seed)},
        "stats": dict(stats),
        "pages_written": written,
        "groups_seen": len(groups),
    }
    (rundir / "run.json").write_text(json.dumps(runjson, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUTROOT / "latest.txt").write_text(run_id, encoding="utf-8")
    print("STATS", json.dumps(dict(stats), ensure_ascii=False), flush=True)
    print("SUBJECT_PAGES_DONE groups=%d written=%d run=%s" % (len(groups), written, run_id), flush=True)


if __name__ == "__main__":
    main()
