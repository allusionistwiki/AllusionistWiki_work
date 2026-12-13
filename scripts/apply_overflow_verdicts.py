# -*- coding: utf-8 -*-
"""apply_overflow_verdicts.py — ovf_verdict_v103_*.json（subagent 全件実読裁定）の機械照合・
leaf_relocate 台帳への統合。keep（full_leaf==現葉）は overflow 除去のみ。葉名ゲート:
2..12 字・SEQ regex・CN(cn_gate.find_cn)・ASCII4 字連続禁止・同軸 prefix 一致必須。
overflow 対象外のページ・軸不一致・ゲート不合格は ovf_reject.json へ記録して除去しない。"""
import json, re, sys, unicodedata
from pathlib import Path
from collections import Counter

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
BASE = W / "work/yuragi"
LC = BASE / "leaf_clusters"
SM = BASE / "system_index" / "system_map.json"
SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|No[.\s]?\d+$|同系\d+|同系対\d+", re.I)
sys.path.insert(0, str(W / "scripts"))
try:
    from cn_gate import find_cn as _find_cn
    def has_cn(s): return bool(_find_cn(s)[0])
except Exception:
    def has_cn(s): return False

def name_ok(name):
    if not (2 <= len(name) <= 12):
        return False
    if SEQ_RE.search(name):
        return False
    if has_cn(name):
        return False
    if re.search(r"[A-Za-z]{4,}", name):
        return False
    return True

def main():
    sm = json.loads(SM.read_text(encoding="utf-8"))
    leaves = set(v for v in sm.values() if isinstance(v, str))
    rel = json.loads((LC / "leaf_relocate.json").read_text(encoding="utf-8"))
    ovf = json.loads((LC / "relocate_overflow.json").read_text(encoding="utf-8"))
    stats = Counter()
    rejects = []
    for f in sorted(LC.glob("ovf_verdict_v103_*.json")):
        for r in json.loads(f.read_text(encoding="utf-8")).get("verdicts", []):
            page, tgt = r.get("page"), r.get("full_leaf")
            if page not in ovf:
                rejects.append({"page": page, "tgt": tgt, "why": "not_in_overflow"})
                continue
            cur = sm.get(page)
            if cur is None:
                rejects.append({"page": page, "tgt": tgt, "why": "page_absent_map"})
                continue
            if tgt == cur:
                # keep は no-op：軸・葉名ゲート不要（現葉維持の宣言）
                ovf.pop(page)
                stats["keep"] += 1
                continue
            if not isinstance(tgt, str) or tgt.count("/") != 2:
                rejects.append({"page": page, "tgt": tgt, "why": "bad_path"})
                continue
            if "/".join(tgt.split("/")[:2]) != "/".join(ovf[page].split("/")[:2]):
                rejects.append({"page": page, "tgt": tgt, "why": "axis_mismatch"})
                continue
            name = tgt.split("/")[-1]
            if not name_ok(name):
                rejects.append({"page": page, "tgt": tgt, "why": "leaf_name_gate"})
                continue
            if tgt in leaves and len([p for p, s in sm.items() if s == tgt]) >= 20 and tgt not in rel:
                rejects.append({"page": page, "tgt": tgt, "why": "target_full20"})
                continue
            rel[page] = tgt
            ovf.pop(page)
            stats["relocate"] += 1
            if tgt not in leaves:
                stats["new_leaf"] += 1
    (LC / "leaf_relocate.json").write_text(json.dumps(rel, ensure_ascii=False, indent=1), encoding="utf-8")
    (LC / "relocate_overflow.json").write_text(json.dumps(ovf, ensure_ascii=False, indent=1), encoding="utf-8")
    (LC / "ovf_reject.json").write_text(json.dumps(rejects, ensure_ascii=False, indent=1), encoding="utf-8")
    print("OVF_APPLY keep=%d relocate=%d new_leaf=%d reject=%d overflow_left=%d" % (
        stats["keep"], stats["relocate"], stats["new_leaf"], len(rejects), len(ovf)))
    for r in rejects[:10]:
        print("REJ", r["page"], r["tgt"], r["why"])

main()
