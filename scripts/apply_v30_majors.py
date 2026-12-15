# -*- coding: utf-8 -*-
"""apply_v30_majors.py — audit_v30_summary.json の major 是正を system_map へ直接適用。
classify merge は LLM 台帳 re-stamp で葉ゲートに回帰するため（v104_bad/v116_aborted 型）、
major 是正は verdict 台帳登録 + map 直接適用で流す（恒久レーン）。
1 件葉は同系統容量 <20 葉へ吸収。GATE_CLEAN（2..20・SEQ0）で成功 exit 0。"""
import json, sys
from pathlib import Path
from collections import Counter

BASE = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi")
SI = BASE / "system_index"
VP = BASE / "system_verdicts.json"
SMF = SI / "system_map.json"


def main():
    v = json.loads(VP.read_text(encoding="utf-8"))
    sm = json.loads(SMF.read_text(encoding="utf-8"))
    s = json.loads((SI / "audit_v30_summary.json").read_text(encoding="utf-8"))
    added = applied = 0
    for m in s.get("majors", []):
        p, fix = m.get("page"), m.get("fix")
        cur = sm.get(p)
        if not cur:
            continue
        parts = cur.split("/")
        if fix == "META":
            now = "/".join([parts[0], "メタ・コミュニティ", parts[2]])
        elif fix and fix.count("/") >= 2:
            now = fix
        else:
            continue
        if p not in v:
            v[p] = {"was": cur, "now": now, "cause": m.get("cause"),
                    "src": "v30-audit %s lane%s" % (m.get("id"), m.get("_lane"))}
            added += 1
        vd = v[p] if isinstance(v.get(p), dict) else None
        now = (vd.get("now") if vd else None) or now
        if sm.get(p) != now:
            sm[p] = now
            applied += 1
    VP.write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding="utf-8")
    # 1 件葉吸収
    absorbed = 0
    for _ in range(80):
        c = Counter(sm.values())
        singles = [leaf for leaf, n in c.items() if n == 1]
        if not singles:
            break
        for leaf in singles:
            pages = [p for p, x in sm.items() if x == leaf]
            if len(pages) != 1:
                continue
            p = pages[0]
            parts = leaf.split("/")
            target = None
            for scope in ("/".join(parts[:2]) + "/", parts[0] + "/"):
                cand = [(n, l) for l, n in c.items()
                        if l.startswith(scope) and 2 <= n <= 19 and l != leaf]
                if cand:
                    cand.sort(key=lambda x: -x[0])
                    target = cand[0][1]
                    break
            if target:
                sm[p] = target
                absorbed += 1
    c = Counter(sm.values())
    mn, mx = min(c.values()), max(c.values())
    print("verdicts_added %d applied %d absorbed %d leaves %d min %d max %d"
          % (added, applied, absorbed, len(c), mn, mx), flush=True)
    assert mn >= 2 and mx <= 20, "LEAF GATE FAIL min=%s max=%s" % (mn, mx)
    SMF.write_text(json.dumps(sm, ensure_ascii=False, indent=1), encoding="utf-8")
    print("APPLY_V30_CLEAN", flush=True)


if __name__ == "__main__":
    main()
