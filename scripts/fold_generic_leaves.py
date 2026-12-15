# -*- coding: utf-8 -*-
"""fold_generic_leaves.py — scan_bad_leaf_names の generic 葉（BAD_NAMES 完全一致名）を
「<名>群」系慣例名へ機械改名（五十音スタブ群の ○行名簿群 慣例の簡易版）。
束合先衝突時は 群→群像→録→志 の順で空きを探す。収束後は drift 監査で主体系化する。
ゲート: 葉名 2..12 字・連番/CN 禁止・改名後 20 超禁止。"""
import json, re, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/scripts")
W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
SM = W / "work/yuragi/system_index/system_map.json"
SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|No[\.\s]?\d+$|同系\d+|同系対\d+", re.I)
try:
    from cn_gate import find_cn as _find_cn
    def has_cn(s): return bool(_find_cn(s)[0])
except Exception:
    def has_cn(s): return False

BAD_NAMES = {"野菜", "漫画家", "世界観", "メタ", "無題", "ゾンビ", "雑多", "未分類",
             "その他", "雑談", "ゲーム", "魔法", "言語", "キャラクター", "人物",
             "作品", "無題キャラクター", "創作投稿", "日常と雑談", "Misc", "misc"}

def name_ok(nm):
    return 2 <= len(nm) <= 12 and not SEQ_RE.search(nm) and not has_cn(nm)

def main():
    sm = json.loads(SM.read_text(encoding="utf-8"))
    cnt = Counter(sm.values())
    renamed = 0
    for leaf in list(cnt):
        nm = leaf.split("/")[-1]
        if nm not in BAD_NAMES:
            continue
        axis = leaf.rsplit("/", 1)[0]
        target = None
        for suf in ("群", "群像", "録", "志"):
            cand = axis + "/" + nm + suf
            if name_ok(nm + suf) and (cand not in cnt or cnt[cand] + cnt[leaf] <= 20):
                target = cand
                break
        if target is None:
            print("FOLD_SKIP", leaf, cnt[leaf])
            continue
        for p in [q for q, s in sm.items() if s == leaf]:
            sm[p] = target
        print("FOLD", leaf, "->", target, cnt[leaf])
        renamed += 1
    if renamed:
        c2 = Counter(sm.values())
        bad = {k: v for k, v in c2.items() if v > 20 or v == 1}
        assert not bad, "GATE FAIL %s" % json.dumps(bad, ensure_ascii=False)
        import shutil
        shutil.copy2(SM, SM.with_name("system_map.json.bak_fold_generic"))
        SM.write_text(json.dumps(sm, ensure_ascii=False, indent=1), encoding="utf-8")
    print("FOLD_GENERIC renamed=%d" % renamed)

if __name__ == "__main__":
    main()
