# -*- coding: utf-8 -*-
"""apply_v30_majors.py — audit_v30_summary.json の major 是正を system_map へ直接適用。
classify merge は LLM 台帳 re-stamp で葉ゲートに回帰するため（v104_bad/v116_aborted 型）、
major 是正は verdict 台帳登録 + map 直接適用で流す（恒久レーン）。
1 件葉は同系統容量 <20 葉へ吸収。GATE_CLEAN（2..20・SEQ0）で成功 exit 0。"""
import json, os, sys
from pathlib import Path
from collections import Counter

# 監査版は env で選択（既定 v30・恒久レーンとして v31/v32... へ再使用）
VER = os.environ.get("YJ_APPLY_VER", "v30")

BASE = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi")
SI = BASE / "system_index"
VP = BASE / "system_verdicts.json"
SMF = SI / "system_map.json"
RENAME = SI / "leaf_clusters" / "seq_rename.json"


def main():
    v = json.loads(VP.read_text(encoding="utf-8"))
    sm = json.loads(SMF.read_text(encoding="utf-8"))
    s = json.loads((SI / "audit_v30_summary.json").read_text(encoding="utf-8"))
    # 台帳登録後に葉名が改名された場合、fix 先を seq_rename 台帳で追随させる
    # （旧名葉への移動は改名済み葉と同名新葉を量産して分裂させる — 叶名再マッチング）
    leaves_set = set(x for x in sm.values() if isinstance(x, str))
    ren = json.loads(RENAME.read_text(encoding="utf-8")) if RENAME.is_file() else {}

    def remap(t):
        seen = set()
        while t not in leaves_set and t in ren and t not in seen:
            seen.add(t)
            t = ren[t]
        return t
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
        now = remap((vd.get("now") if vd else None) or now)
        if sm.get(p) != now:
            sm[p] = now
            applied += 1
    VP.write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding="utf-8")
    # 1 件葉吸収
    absorbed = 0
    c = Counter(sm.values())
    for _ in range(80):
        singles = [leaf for leaf, n in c.items() if n == 1]
        if not singles:
            break
        for leaf in singles:
            if c.get(leaf, 0) != 1:
                continue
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
                # 逐件で容量を再計算（同一ラウンドの批量吸収で over20 を作らない）
                c[leaf] -= 1
                c[target] += 1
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
