# -*- coding: utf-8 -*-
"""apply_sheet_verdicts.py — seq/split シート裁定台帳の機械 apply（葉ゲート残留レーン）。

入力: work/yuragi/leaf_clusters/seq_verdict_*.json（{leaf,action rename|relocate|maintain,new_leaf,relocate_to,note}）
      work/yuragi/leaf_clusters/split_verdict_*.json（{leaf,page,new_leaf}）
seq: rename = 葉パス leaf -> 同一 (L1,L2) 配下 leaf 名 new_leaf へ全ページ書換。
     relocate = 葉内全ページ（または [{page,relocate_to}] 指定）を既存葉パスへ移設。
split: page -> new_leaf（同一 (L1,L2) の leaf 名）へ割当。
検証: 旧葉が現行 map に実在（leaf_in_map カバレッジ印字・不在は SKIP=吸収済みのことが多い）、
      新葉名 2..12 字・連番 regex 禁止・CN(cn_gate.find_cn) 禁止、移設先葉の実在。
      単一 (L1,L2) への束合で over20 化することは想定（後段 apply_leaf_clusters 細分へ）。
出力: system_map.json 直接更新（起動時 .bak_seqverdict 付き）。統計 1 行印字。
"""
import json, re, sys, shutil, unicodedata
from pathlib import Path
from collections import Counter

BASE = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi")
MAPF = BASE / "system_index" / "system_map.json"
LED = BASE / "leaf_clusters"
SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|No[\.\s]?\d+$|同系\d+|同系対\d+", re.I)
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from cn_gate import find_cn as _find_cn
    def has_cn(s): return bool(_find_cn(s)[0])
except Exception:
    def has_cn(s): return False


def leaf_ok(name):
    if not (2 <= len(name) <= 12):
        return False
    if SEQ_RE.search(name):
        return False
    if has_cn(name):
        return False
    return True


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "seq"
    m = json.loads(MAPF.read_text(encoding="utf-8"))
    pages_by_leaf = {}
    for p, s in m.items():
        if isinstance(s, str):
            pages_by_leaf.setdefault(s, []).append(p)
    shutil.copy2(MAPF, MAPF.with_name(MAPF.name + ".bak_sheetapply"))
    stats = Counter()
    if mode == "seq":
        for f in sorted(LED.glob("seq_verdict_*.json")):
            for r in json.loads(f.read_text(encoding="utf-8")):
                leaf = r.get("leaf")
                act = str(r.get("action", "")).lower()
                if leaf not in pages_by_leaf:
                    stats["skip_leaf_absent"] += 1
                    continue
                pages = pages_by_leaf[leaf]
                if act == "maintain":
                    stats["maintain"] += 1
                    continue
                if act == "rename":
                    new = (r.get("new_leaf") or "").strip()
                    if not leaf_ok(new):
                        print("BADNAME", leaf, "->", repr(new))
                        stats["skip_badname"] += 1
                        continue
                    target = "/".join(leaf.split("/")[:-1]) + "/" + new
                    if target == leaf:
                        stats["noop"] += 1
                        continue
                    # 現行 map から葉所属ページを引く（同一 run 先の relocate を追い越しで戻さない）
                    for p in [q for q, s in m.items() if s == leaf]:
                        m[p] = target
                    stats["rename_pages"] += len(pages)
                    stats["rename_leaves"] += 1
                elif act == "relocate":
                    rl = r.get("relocate_to")
                    if isinstance(rl, list):
                        for it in rl:
                            p, dst = it.get("page"), it.get("relocate_to")
                            cand = find_page(m, p)
                            if cand and dst in pages_by_leaf:
                                m[cand] = dst
                                stats["relocate_pages"] += 1
                            else:
                                print("RELOC_SKIP", p, dst)
                                stats["skip_reloc"] += 1
                    elif isinstance(rl, str) and rl in pages_by_leaf:
                        for p in pages:
                            m[p] = rl
                        stats["relocate_pages"] += len(pages)
                        stats["relocate_leaves"] += 1
                    else:
                        print("RELOC_SKIP_LEAF", leaf, repr(rl))
                        stats["skip_reloc"] += 1
    elif mode == "split":
        files = sorted(LED.glob("split_verdict_*.json"))
        if len(sys.argv) > 2:
            only = set(sys.argv[2].split(","))
            files = [f for f in files if f.name in only]
        for f in files:
            for r in json.loads(f.read_text(encoding="utf-8")):
                leaf, page, new = r.get("leaf"), r.get("page"), (r.get("new_leaf") or "").strip()
                if not leaf_ok(new):
                    print("BADNAME", leaf, page, repr(new))
                    stats["skip_badname"] += 1
                    continue
                cand = find_page(m, page)
                if cand is None:
                    print("PAGE_MISS", leaf, page)
                    stats["skip_page_missing"] += 1
                    continue
                target = "/".join(leaf.split("/")[:-1]) + "/" + new
                m[cand] = target
                stats["split_assign"] += 1
    MAPF.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    lc = Counter(v for v in m.values() if isinstance(v, str))
    seq = [k for k in lc if SEQ_RE.search(k.split("/")[-1])]
    over = [k for k, v in lc.items() if v > 20]
    singles = [k for k, v in lc.items() if v < 2]
    print("APPLY_STATS", json.dumps(dict(stats), ensure_ascii=False))
    print("LEAVES=%d SEQ_LEFT=%d MIN=%d MAX=%d OVER20=%d SINGLE=%d PAGES=%d" % (
        len(lc), len(seq), min(lc.values()), max(lc.values()), len(over), len(singles), len(m)))
    print("APPLY_SHEET_VERDICTS DONE mode=%s" % mode)


def l2_of(leaf):
    parts = leaf.split("/")
    return parts[1] if len(parts) > 1 else ""


def find_page(m, page):
    if page in m:
        return page
    stem = page.split("/")[-1]
    if not stem.endswith(".md"):
        stem += ".md"
    for p in m:
        if p.endswith("/" + stem):
            return p
    return None


if __name__ == "__main__":
    main()
