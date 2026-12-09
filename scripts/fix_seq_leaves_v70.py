# -*- coding: utf-8 -*-
"""v70-A2: 連番名称のまま残った葉（同系N / 主体系・01 型）を LLM で主体系細分へ収束させる最終レーン。

gen_seq_rename（1 葉=1 名）で「既存名と衝突して名前が出せない」葉は、葉内を 2..20 の
主体系サブグループへ分割する。既存同名グループへの合流は合流後 20 件超にならなければ許可。
台帳: leaf_clusters/seq_fix_state.json（葉単位冪等・再起動で継続）。
"""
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
STATE = OUTDIR / "seq_fix_state.json"
CACHE_FP = OUTDIR / "seq_fix_cache.json"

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
    if nm in ("未分類", "その他", "雑談", "misc"):
        return ""
    if has_cn(nm):
        return ""
    return nm


QUALIFY = bool(os.environ.get("YJ_SEQFIX_QUALIFY"))


def prefix_cluster(pages, parent, lv, siblings):
    """leftover をタイトル接頭（連番サフィックス除去後）で決定論クラスタ。
    各群 2..20・名称は接頭そのもの（連番・CN ゲート適用）・既存同名とは合流しない。"""
    fams = {}
    for p in pages:
        t = p.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        stem = re.sub(r"[_・\s]*[0-9０-９]+$", "", t)
        stem = re.sub(r"\(.*?\)", "", stem).replace("_", "").strip(" ・")
        if len(stem) < 2:
            continue
        fams.setdefault(stem, []).append(p)
    moved = 0
    for stem, fam in sorted(fams.items(), key=lambda kv: -len(kv[1])):
        nm = clean_name(stem)
        if not nm or len(fam) < 2:
            continue
        tgt = None
        for other, op in siblings.items():
            if norm_name(other.split("/")[-1]) == norm_name(nm):
                tgt = other
                break
        if tgt is None:
            cand = parent + "/" + nm
            if len(lv.get(cand, [])) + len(fam) > 20:
                continue
            tgt = cand
        elif len(lv.get(tgt, [])) + len(fam) > 20:
            continue
        for p in fam:
            sm[p] = tgt
            lv.setdefault(tgt, []).append(p)
            moved += 1
    return moved


def call_cached(prompt, tries=5):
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


def main():
    global sm
    sm = json.loads(SM.read_text(encoding="utf-8"))
    pages_before = len(sm)

    def leaves_of():
        d = {}
        for p, v in sm.items():
            d.setdefault(v, []).append(p)
        return d

    def save():
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
        SM.write_text(json.dumps(sm, ensure_ascii=False), encoding="utf-8")

    targets = []
    lv = leaves_of()
    for leaf, pages in lv.items():
        if SEQ_RE.search(leaf.split("/")[-1]) and leaf not in state:
            targets.append(leaf)
    print("SEQ FIX TARGETS:", len(targets), flush=True)

    for leaf in sorted(targets, key=lambda x: -len(lv[x])):
        parts = leaf.split("/")
        if len(parts) != 3:
            state[leaf] = "skip(shape)"
            save()
            continue
        parent = parts[0] + "/" + parts[1]
        pages = sorted(lv[leaf])
        siblings = {}
        for other, op in lv.items():
            if other.startswith(parent + "/") and other != leaf:
                siblings[other] = len(op)
        sib_names = sorted({o.split("/")[-1] for o in siblings})
        lines = ["%d|%s" % (j + 1, p.rsplit("/", 1)[-1].rsplit(".", 1)[0]) for j, p in enumerate(pages)]
        prompt = (
            "あなたは『ゆらぎの神話』の編集者です。「%s」ドメイン・「%s」世界のページ群（%d件）を、"
            "共通の主体系を持つグループへ分割してください。\n"
            "- 各グループは2〜20件（1件にしない）。\n"
            "- グループ名は2〜12字で主体を表す日本語（連番・「雑多」「未分類」・簡体字は不可）。\n"
            "- 既存グループ名に合流してよい: %s\n"
            "  ただし合流後の合計が20件超になる既存名は使わない。\n"
            "- 出力は1グループ1行、他出力なし:\n細分名|番号,番号,...\n\n対象ページ:\n"
            % (parts[0], parts[1], len(pages), "、".join(sib_names[:25]) if sib_names else "（なし）")
        )
        if QUALIFY:
            prompt += (
                "\n注: 既存グループ名（%s）はこのページ群と同一主題の続きのことがあります。"
                "既存名そのものは使用不可（既存は 20 件上限で満杯）。内容を区別する主題名を作ってください:\n"
                "例: 前篇・後篇・設定記述・登場人物名・舞台名 などの区別語を主題に含めた 2〜12 字（数字連番は不可）。\n"
                % ("、".join(sib_names[:8]) if sib_names else "なし")
            )
        out = call_cached(prompt + "\n".join(lines) + "\n")
        assigned = {}
        groups = {}
        for ln in out.splitlines():
            if "|" not in ln:
                continue
            nm, _, nums = ln.partition("|")
            nm = clean_name(nm)
            if not nm:
                continue
            ids = [int(x) for x in re.findall(r"\d+", nums)]
            ids = [i for i in ids if 1 <= i <= len(pages) and pages[i - 1] not in assigned]
            if len(ids) < 2:
                continue
            groups.setdefault(nm, []).extend(ids)
        # resolve group -> leaf path, merging into existing siblings when <=20
        for nm, ids in groups.items():
            tgt = None
            for other, op in siblings.items():
                if norm_name(other.split("/")[-1]) == norm_name(nm):
                    if op + len(ids) <= 20:
                        tgt = other
                    break
            if tgt is None:
                cand = parent + "/" + nm
                if len(lv.get(cand, [])) + len(ids) > 20:
                    continue
                tgt = cand
            for i in ids:
                p = pages[i - 1]
                sm[p] = tgt
                assigned[p] = tgt
                lv.setdefault(tgt, []).append(p)
        lv.pop(leaf, None)
        lv = {k: [p for p in v if sm.get(p) == k] for k, v in lv.items()}
        rem = [p for p in pages if sm.get(p) == leaf]
        subnames = sorted({sm[p].split("/")[-1] for p in pages if sm.get(p) != leaf})
        # second pass: assign leftovers to produced group names
        for _try in range(2):
            if not rem or not subnames:
                break
            chunk = rem[:12]
            lines2 = ["%d|%s" % (j + 1, p.rsplit("/", 1)[-1].rsplit(".", 1)[0]) for j, p in enumerate(chunk)]
            p2 = ("あなたは『ゆらぎの神話』の編集者です。以下のページを、列挙されたグループ名のどれか1つに帰属させてください。\n"
                  "- 必ず列挙されたグループ名のどれか1つを選ぶ（新規名は作らない）。\n- 日本語のみ。\n"
                  "出力は1ページ1行、他出力なし:\n番号|グループ名\n\nグループ名:\n" + "、".join(subnames) + "\n\n対象ページ:\n"
                  + "\n".join(lines2) + "\n")
            out2 = call_cached(p2, tries=3)
            for ln in out2.splitlines():
                if "|" not in ln:
                    continue
                a, _, nm = ln.partition("|")
                m = re.search(r"\d+", a)
                if not m:
                    continue
                idx = int(m.group())
                nm = clean_name(nm)
                if not nm or idx < 1 or idx > len(chunk):
                    continue
                tgt = None
                for cand in subnames:
                    if norm_name(cand) == norm_name(nm):
                        tgt = parent + "/" + cand
                        break
                if tgt is None:
                    continue
                p = chunk[idx - 1]
                if len(lv.get(tgt, [])) + 1 > 20:
                    continue
                sm[p] = tgt
                lv.setdefault(tgt, []).append(p)
                rem = [q for q in rem if sm.get(q) == leaf]
        if rem:
            mv = prefix_cluster(rem, parent, lv, siblings)
            rem = [p for p in pages if sm.get(p) == leaf]
            print("PREFIXCLUSTER", leaf, "moved:", mv, "left:", len(rem), flush=True)
        state[leaf] = "resolved" if not rem else ("left:" + str(len(rem)))
        save()
        print("FIX", leaf, "assigned:", len(assigned), "left:", len(rem), flush=True)
        time.sleep(1)

    # final mechanical verify
    lc = Counter(v for v in sm.values())
    seq_left = [k for k in lc if SEQ_RE.search(k.split("/")[-1])]
    sizes = list(lc.values())
    print("pages:", pages_before, "->", len(sm), "leaves:", len(lc))
    print("DONE seq_left:", len(seq_left), "min:", min(sizes), "max:", max(sizes), flush=True)
    for k in seq_left[:20]:
        print("LEFT", k, "pages", lc[k], flush=True)
    print("=== SEQ_FIX DONE ===", flush=True)
    sys.exit(0 if (not seq_left and min(sizes) >= 2 and max(sizes) <= 20 and len(sm) == pages_before) else 1)


if __name__ == "__main__":
    main()
