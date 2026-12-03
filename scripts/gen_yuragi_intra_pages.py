# -*- coding: utf-8 -*-
"""Lane Q: 作中実体ページ決定論組立（ベンチマーク 4000+ 超え目標・LLM 消費なし）。

入力:
 - Lane M 抽出台帳 work/yuragi/L1/runs/20261122T1600_l1intra/extract/*.jsonl
   （{term, usage, quotes[{q, ref}]} per unit）
出力: work/yuragi/L1/runs/20261122T2100_l1enQ/entities/<slug>.md
   （frontmatter term/type/count + 概要=篇別 usage + 逐語引用+ref + 関連導線）
冪等: 再実行で全件再生成。publish は最新 *_l1en run を本体とし旧 *_l1en（K 51 記事）を継承する。
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_yuragi_allusions as ex
from cn_gate import find_cn

W = Path(ex.__file__).resolve().parent.parent
SRC = [W / "work/yuragi/L1/runs/20261123T1200_l1intra3/extract",
       W / "work/yuragi/L1/runs/20261122T1700_l1intra2/extract",
       W / "work/yuragi/L1/runs/20261122T1600_l1intra/extract"]
OUT = W / "work/yuragi/L1/runs/20261122T2100_l1en"


def jl(p: Path):
    if not p.is_file():
        return []
    out = []
    for l in p.read_bytes().decode("utf-8", "replace").splitlines():
        if not l.strip():
            continue
        try:
            r = json.loads(l)
        except Exception:
            continue
        if isinstance(r, dict) and "_meta" in r:
            continue
        out.append(r)
    return out


def main():
    (OUT / "entities").mkdir(parents=True, exist_ok=True)
    for old in (OUT / "entities").glob("*.md"):
        old.unlink()
    # 原文 body 全集（引用逐語検証ゲート）
    bodies: dict = {}
    SD_CACHE: dict = {}
    uids = []
    for _sd in SRC:
        if not _sd.is_dir():
            continue
        for jf in sorted(_sd.glob("*.jsonl")):
            u = jf.stem.rsplit("_", 1)[0] if (jf.stem.count("_") >= 1 and jf.stem.rsplit("_", 1)[1].isdigit()) else jf.stem
            if u not in uids:
                uids.append(u)
    for uid in uids:
        try:
            sd, meta = ex.unit_dir(uid)
            SD_CACHE[uid] = sd
        except Exception:
            continue
        for r in jl(sd / "structured.jsonl"):
            bodies[f"{uid}:{r.get('post_no')}"] = str(r.get("body", ""))
        bodies[uid] = "\n".join(bodies[f"{uid}:{r.get('post_no')}"]
                                for r in jl(sd / "structured.jsonl")
                                if f"{uid}:{r.get('post_no')}" in bodies)
    merged: dict = {}
    for _sdir in SRC:
     if not _sdir.is_dir():
        continue
     for jf in sorted(_sdir.glob("*.jsonl")):
        uid = jf.stem.rsplit("_", 1)[0] if (jf.stem.count("_") >= 1 and jf.stem.rsplit("_", 1)[1].isdigit()) else jf.stem
        for it in jl(jf):
            t = str(it.get("term", "")).strip()
            if not t:
                continue
            m = merged.setdefault(t, {"disp": t, "units": {}})
            qs = []
            for q0 in (it.get("quotes") or []):
                if isinstance(q0, dict) and q0.get("q"):
                    qs.append((str(q0.get("ref", uid)), str(q0["q"])[:220]))
            m["units"].setdefault(uid, []).append((str(it.get("usage", ""))[:220], qs))
    n = 0
    cn_drop = []
    for term, m in sorted(merged.items()):
        # CN_CHAR ゲート: 台帳 usage（LLM 生成文）に簡体字混入なら当該篇エントリを除外
        units_ok = {}
        for uid, entries in m["units"].items():
            keep = []
            _seen_u, _seen_q = set(), set()
            for usage, qs in entries:
                hits, _ = find_cn(usage)
                qhits = sum(len(find_cn(q)[0]) for _, q in qs)
                # メタ自己除外記述ゲート: usage に抽出対象外の自己判断が書かれた項目は記事化しない
                if re.search(r"抽出対象外|対象外（一般名詞|抽出対象とはしない", usage):
                    continue
                # 引用逐語検証: 引用元 ref の原文（投稿 body or 篇全文）に逐語で存在すること
                qs_ok = []
                import unicodedata as _ud0
                for ref, q in qs:
                    src = bodies.get(ref) or bodies.get(ref.split(":")[0]) or bodies.get(uid, "")
                    def _nm(s):
                        s = _ud0.normalize("NFKC", str(s))
                        return re.sub(r"[\s\u3000]+", "", s).replace("ー", "〜")
                    norm_q = _nm(q)
                    norm_src = _nm(src)
                    if norm_q and norm_q in norm_src:
                        qs_ok.append((ref, q))
                if hits or qhits or not qs_ok:
                    cn_drop.append((term, uid))
                    continue
                # 密度ゲート（決定論）: 同一篇内の同一 usage 重複・引用完全重複を統合
                def _kn(s):
                    s = _ud0.normalize("NFKC", str(s))
                    return re.sub(r"[\s\u3000]+", "", s)
                ku = _kn(usage)
                _seen_in = set()
                qs_ded = []
                for r, q in qs_ok:
                    _kq = _kn(q)
                    if _kq in _seen_q or _kq in _seen_in:
                        continue
                    _seen_in.add(_kq)
                    qs_ded.append((r, q))
                if ku in _seen_u or not qs_ded:
                    continue
                _seen_u.add(ku)
                for _r, _q in qs_ded:
                    _seen_q.add(_kn(_q))
                keep.append((usage, qs_ded))
            if keep:
                units_ok[uid] = keep
        if not units_ok:
            continue
        m2 = {"disp": m["disp"], "units": units_ok}
        slug = ex.norm(term).replace("・", "_").replace("＝", "=")
        slug = re.sub(r'[\\/:*?"<>|]', "_", slug)
        slug = slug.replace("[", "【").replace("]", "】")  # wikilink 構文制約: 括弧を全角へ
        slug = slug[:120]
        if not slug:
            continue
        us = sorted(m2["units"].items())
        lines = ["---", f'title: "{term}"', "run: 20261122T2100_l1en",
                 f'term: "{term}"', 'type: "作中実体"', f"count: {len(us)}",
                 f'link_audit: "20261122T2100_l1en_deterministic"', "---", "",
                 f"# {term}（ゆらぎの神話）", "", "## 使用状況（篇横断・逐語引用＋ref 付き）", ""]
        for uid, entries in us:
            lines.append(f"### [[units/{uid}|{uid}]]")
            lines.append("")
            for usage, qs in entries[:2]:
                if usage:
                    lines.append(usage)
                for ref, q in qs[:2]:
                    pno = ref.split(":")[-1] if ":" in ref else ""
                    # 常に台帳の unit（uid）をリンク対象にする（ref の base 表記は信用しない）
                    post_ids = {str(r.get("post_no")) for r in jl(SD_CACHE.get(uid, Path(".")) / "structured.jsonl")} if uid in SD_CACHE else set()
                    disp = f"{ref}"
                    if not pno.isdigit():
                        disp = uid  # 偽 ref 表記（「投稿番号」等）は表示から出さない
                    if pno.isdigit() and pno in post_ids:
                        lines.append(f"> 「{q}」 [[full/{uid}#post-{pno}|{disp}]]")
                    else:
                        lines.append(f"> 「{q}」 [[full/{uid}|{disp}]]")
                lines.append("")
        lines += ["---", "",
                  "※ 本記事は作中側抽出（Lane M）台帳からの決定論組立（v0.14 創作活動基準）。",
                  "→ [[entities_index|実体索引]] ／ [[entities_map/index|体系版索引]]", ""]
        (OUT / "entities" / f"{slug}.md").write_text("\n".join(lines), encoding="utf-8")
        n += 1
    # Lane Y: 関連実体欄（同一篇共起 count の決定論クロリンク・生成済ページ間のみ）
    import collections as _cy
    term_units = {t: set(m2all["units"].keys()) for t, m2all in merged.items()}
    unit_terms = _cy.defaultdict(set)
    for t, us in term_units.items():
        for u in us:
            unit_terms[u].add(t)
    cooc = _cy.defaultdict(_cy.Counter)
    for u, ts in unit_terms.items():
        ts = sorted(ts)
        for a in range(len(ts)):
            for b in range(a + 1, len(ts)):
                cooc[ts[a]][ts[b]] += 1
                cooc[ts[b]][ts[a]] += 1
    written_terms: dict = {}
    for tp in (OUT / "entities").glob("*.md"):
        tm = re.search(r'term: "([^"]+)"', tp.read_text(encoding="utf-8", errors="replace"))
        if tm:
            written_terms[tm.group(1)] = tp
    _y_linked = 0
    for t, p in written_terms.items():
        tops = [(o, c) for o, c in cooc.get(t, _cy.Counter()).most_common(8)
                if o != t and o in written_terms and c >= 2]
        if not tops:
            continue
        sec = "\n\n## 関連実体（同一篇への共起）\n\n" + "".join(
            f"- [[entities/{written_terms[o].stem}|{o}]]（共起 {c} 篇）\n" for o, c in tops)
        txt = p.read_text(encoding="utf-8", errors="replace")
        if "## 関連実体" not in txt:
            p.write_text(txt.rstrip() + sec + "\n", encoding="utf-8")
            _y_linked += 1
    print(f"[laneQ] merged={len(merged)} written={n} gate_drop(usage/引用不合格)={len(cn_drop)} laneY_rel={_y_linked}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
