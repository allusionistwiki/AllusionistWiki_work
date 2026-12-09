# -*- coding: utf-8 -*-
"""v70-A3: 既存同名グループが 20 件で満杯なために rename が空振りした連番葉の最終収束。

対象葉（親 P / 主体系 B の連番葉）と、同じ親の同名グループ P/B の全ページを 1 つの
プールとして LLM に実読分割させ、各 2..20 件・名前が既存名と非同一の主体系グループへ配る。
決定論フォールバック（タイトル連番順の範囲分割）で未割り当てを残さない。
台帳: leaf_clusters/pool_split_state.json（葉単位冪等）。"""
import json, re, sys, time, os, hashlib, unicodedata
from pathlib import Path
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_yuragi_l1_gen import call_llm
try:
    from cn_gate import find_cn as _find_cn
    def has_cn(s):
        return bool(_find_cn(s)[0])
except Exception:
    def has_cn(s):
        return False

W = Path(__file__).resolve().parent.parent
SM = W / "work/yuragi/system_index/system_map.json"
OUTDIR = W / "work/yuragi/system_index/leaf_clusters"
STATE = OUTDIR / "pool_split_state.json"
CACHE_FP = OUTDIR / "pool_split_cache.json"

SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|No[.\s]?\d+$|同系\d+|同系対\d+", re.I)

try:
    CACHE = json.loads(CACHE_FP.read_text(encoding="utf-8"))
except Exception:
    CACHE = {}
try:
    state = json.loads(STATE.read_text(encoding="utf-8"))
except Exception:
    state = {}


def norm_name(nm):
    return unicodedata.normalize("NFKC", nm).replace(" ", "").replace("　", "")


def clean_name(nm):
    nm = norm_name(nm.strip())
    nm = re.sub(r"^(グループ名|名前|名称|主体系名)[:：]", "", nm)
    nm = nm.strip("「」『』\"' ").splitlines()[0] if nm.strip() else ""
    nm = re.sub(r"[。．]$", "", nm)
    if not nm or len(nm) < 2 or len(nm) > 16:
        return ""
    if SEQ_RE.search(nm) or nm.startswith("同系") or "雑多" in nm:
        return ""
    if nm in ("未分類", "その他", "雑談", "misc", "無題"):
        return ""
    if has_cn(nm):
        return ""
    return nm


def call_cached(prompt, tries=4):
    key = hashlib.md5(prompt.encode("utf-8")).hexdigest()
    if key in CACHE:
        return CACHE[key]
    for i in range(tries):
        try:
            out = call_llm(prompt, max_tokens=2500)
            if out and out.strip():
                CACHE[key] = out
                CACHE_FP.write_text(json.dumps(CACHE, ensure_ascii=False), encoding="utf-8")
                return out
        except Exception as e:
            print("  llm retry", i, repr(e)[:90], flush=True)
        time.sleep(5 * (2 ** i))
    return ""


def num_key(title):
    m = re.search(r"[_・\s]?([0-9０-９]{1,3})\s*$", title)
    return int(m.group(1)) if m else 0


def main():
    sm = json.loads(SM.read_text(encoding="utf-8"))
    pages_before = len(sm)

    def leafmap():
        d = {}
        for p, v in sm.items():
            d.setdefault(v, []).append(p)
        return d

    def save():
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
        SM.write_text(json.dumps(sm, ensure_ascii=False), encoding="utf-8")

    lv = leafmap()
    targets = [k for k in lv if SEQ_RE.search(k.split("/")[-1]) and k not in state]
    print("POOL SPLIT TARGETS:", len(targets), flush=True)

    for leaf in sorted(targets, key=lambda x: -len(lv[x])):
        parts = leaf.split("/")
        if len(parts) != 3:
            state[leaf] = "skip(shape)"
            save()
            continue
        parent = parts[0] + "/" + parts[1]
        base = re.sub(r"[・(]\d{1,3}[)]?$", "", parts[2])
        base = re.sub(r"同系(対)?\d+", "", base).strip("・")
        base_leaf = parent + "/" + base
        pool = sorted(set(lv.get(leaf, [])) | set(lv.get(base_leaf, [])))
        siblings = {o: len(v) for o, v in lv.items() if o.startswith(parent + "/") and o not in (leaf, base_leaf)}
        sib_names = sorted({o.split("/")[-1] for o in siblings})
        print("POOL", leaf, "base:", base, "size:", len(pool), flush=True)

        def apply_group(nm, ids_pages):
            tgt = parent + "/" + nm
            if len(lv.get(tgt, [])) + len(ids_pages) > 20:
                return False
            for p in ids_pages:
                sm[p] = tgt
                lv.setdefault(tgt, []).append(p)
            return True

        moved = 0
        if len(pool) <= 20:
            tgt = base_leaf
            if len(lv.get(tgt, [])) and tgt != leaf:
                # base leaf exists: pool already includes it; rewrite seq pages into it
                pass
            for p in pool:
                sm[p] = tgt
                moved += 1
            for k in list(lv):
                lv[k] = [p for p in lv[k] if sm.get(p) == k]
            lv[base_leaf] = [p for p, v in sm.items() if v == base_leaf]
            state[leaf] = "merged->" + base_leaf
            save()
            print("MERGE", leaf, "->", base_leaf, moved, flush=True)
            continue

        lines = ["%d|%s" % (i + 1, p.rsplit("/", 1)[-1].rsplit(".", 1)[0]) for i, p in enumerate(pool)]
        prompt = (
            "あなたは『ゆらぎの神話』の編集者です。「%s」ドメイン・「%s」世界の「%s」に関わるページ群 %d 件を、"
            "共通の主体系を持つグループへ分割してください。\n"
            "- 各グループは2〜20件（1件にしない・20件超にしない）。1件も属さないページを作らない。\n"
            "- グループ名は2〜12字の日本語。連番・「雑多」・簡体字は不可。既存グループ名と同名は不可: %s\n"
            "- 元の名前「%s」をそのまま使うグループを作ってよい（その場合は 20 件以内に収める）。\n"
            "  続き・後期の分は「%s後篇」「%s外伝」「%s設定資料」のように主題で区別する名前を使う。\n"
            "出力は1グループ1行、他出力なし:\n細分名|番号,番号,...\n\n対象ページ:\n"
            % (parts[0], parts[1], base, len(pool), "、".join(sib_names[:25]) if sib_names else "（なし）",
               base, base, base, base)
        )
        out = call_cached(prompt + "\n".join(lines) + "\n")
        assigned = set()
        for ln in out.splitlines():
            if "|" not in ln:
                continue
            nm, _, nums = ln.partition("|")
            nm = clean_name(nm)
            if not nm:
                continue
            ids = [int(x) for x in re.findall(r"\d+", nums)]
            pgs = [pool[i - 1] for i in ids if 1 <= i <= len(pool) and pool[i - 1] not in assigned]
            if len(pgs) < 2 or len(pgs) > 20:
                continue
            if apply_group(nm, pgs):
                assigned.update(pgs)
                moved += len(pgs)
        for k in list(lv):
            lv[k] = [p for p in lv[k] if sm.get(p) == k]
        rem = [p for p in pool if sm.get(p) == leaf]
        # deterministic fallback: numeric-order range split with qualified names
        if rem:
            rem.sort(key=lambda p: num_key(p.rsplit("/", 1)[-1].rsplit(".", 1)[0]))
            suffixes = ["後篇", "外伝", "設定資料", "断章", "続編"]
            idx = 0
            while rem and idx < len(suffixes):
                chunk = rem[:20]
                if len(rem) - len(chunk) == 1:
                    chunk = rem[:19]
                nm = clean_name(base + suffixes[idx])
                idx += 1
                if not nm:
                    continue
                if len(chunk) >= 2 and apply_group(nm, chunk):
                    rem = [p for p in rem if sm.get(p) == leaf]
                    moved += len(chunk)
                    print("FALLBACK", leaf, "->", nm, len(chunk), flush=True)
                else:
                    break
            for k in list(lv):
                lv[k] = [p for p in lv[k] if sm.get(p) == k]
            # last resort: fold leftovers into the largest non-seq group in same parent with room
            for p in list(rem):
                best = None
                for other, op in sorted(siblings.items(), key=lambda kv: -len(lv.get(kv[0], []))):
                    if len(lv.get(other, [])) < 20:
                        best = other
                        break
                if best is None:
                    continue
                sm[p] = best
                lv.setdefault(best, []).append(p)
                rem.remove(p)
                moved += 1
                print("FOLD", p, "->", best, flush=True)
        state[leaf] = "resolved" if not rem else ("left:" + str(len(rem)))
        save()
        print("FIX", leaf, "moved:", moved, "left:", len(rem), flush=True)
        time.sleep(1)

    lc = Counter(v for v in sm.values())
    seq_left = [k for k in lc if SEQ_RE.search(k.split("/")[-1])]
    sizes = sorted(lc.values())
    print("pages:", pages_before, "->", len(sm), "leaves:", len(lc), flush=True)
    print("DONE seq_left:", len(seq_left), "min:", sizes[0], "max:", sizes[-1], flush=True)
    for k in seq_left[:20]:
        print("LEFT", k, lc[k], flush=True)
    print("=== POOL_SPLIT DONE ===", flush=True)
    sys.exit(0 if (not seq_left and sizes[0] >= 2 and sizes[-1] <= 20 and len(sm) == pages_before) else 1)


if __name__ == "__main__":
    main()
