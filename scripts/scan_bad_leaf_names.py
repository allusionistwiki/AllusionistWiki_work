# -*- coding: utf-8 -*-
"""scan_bad_leaf_names.py — system 葉名の违反名スキャン（v87d 恒久ゲート）。
固定违反名（一般名）＋ 連番 regex ＋ 篇ID（YJ-T 系）パターンのみで機械判定。
出力: work/yuragi/system_index/bad_leaf_names.json（葉パス→理由）＋ BAD_LEAF_SCAN 行。
判定は一般名の網羅を目指さない（網羅はサンプリング監査のみ。機械名パターンは検出面が狭い）。
"""
import json, re, sys
from pathlib import Path
from collections import Counter

W = Path(__file__).resolve().parent.parent
SM = W / "work/yuragi/system_index/system_map.json"
OUT = W / "work/yuragi/system_index/bad_leaf_names.json"

SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|No[.\s]?\d+$|同系\d+|同系対\d+", re.I)
PID_RE = re.compile(r"YJ-[TP]\d|ch\d{4,5}|p\d{4,}", re.I)
# 固定违反一般名（葉名がこれと完全一致の葉のみ弹く。部分一致は採らない＝偽陽性対策）
BAD_NAMES = {"野菜", "漫画家", "世界観", "メタ", "無題", "ゾンビ", "雑多", "未分類",
             "その他", "雑談", "ゲーム", "魔法", "言語", "キャラクター", "人物",
             "作品", "無題キャラクター", "創作投稿", "日常と雑談", "Misc", "misc"}

sm = json.loads(SM.read_text(encoding="utf-8"))
lc = Counter(sm.values())
bad = {}
for lv in lc:
    name = lv.split("/")[-1]
    if SEQ_RE.search(name):
        bad[lv] = "seq"
    elif PID_RE.search(name):
        bad[lv] = "post_id"
    elif name in BAD_NAMES:
        bad[lv] = "generic"
OUT.write_text(json.dumps(bad, ensure_ascii=False, indent=1), encoding="utf-8")
print("BAD_LEAF_SCAN leaves=%d pages=%d bad=%d" % (len(lc), len(sm), len(bad)), flush=True)
for k, v in sorted(bad.items()):
    print("BADLEAF", v, k, lc[k], flush=True)
sys.exit(1 if bad else 0)
