# -*- coding: utf-8 -*-
"""v98 葉ゲート残留修復レーン（gen_seq_rename の collision20/no-name 残りを回収）。

Phase A rename: 残留 連番/ASCII 葉（全て 2..20 頁）を LLM 主体系名へリネーム。
  新名は「既存葉に存在しない名」のみ採用 → collision20 構造上発生しない。
Phase B split: 20 超葉を LLM グループ化で同一 (L1,L2) 配下の新葉へ分割（各 2..20）。
台帳: leaf_clusters/seq_rename.json / seq_rename_state.json へ和集合追記（冪等）。
system_map.json は .bak_repair_v98 付きで直接更新。全件完了で exit 0。
"""
import json, re, sys, os, time
from pathlib import Path
from collections import Counter, OrderedDict

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_yuragi_l1_gen import call_llm
from cn_gate import find_cn

BASE = HERE.parent / "work" / "yuragi"
OUT = BASE / "system_index"
SM = OUT / "system_map.json"
STATE = OUT / "leaf_clusters" / "seq_rename_state.json"
MAPF = OUT / "leaf_clusters" / "seq_rename.json"

SEQ_RE = re.compile(r"[・(]\d{1,3}[)]?$|第\d+$|No[.\s]?\d+$|同系\d+|同系対\d+", re.I)
ASCII_RE = re.compile(r"[A-Za-z]{4,}")


def clean_name(s: str) -> str:
    s = s.strip().strip('"""\'').strip()
    s = re.sub(r"^[-\s]*(名前|名称|グループ名|主体系名)[：:]\s*", "", s)
    s = s.splitlines()[0] if s.strip() else ""
    s = s.strip().strip('"""\'').strip()
    s = re.sub(r"[。．]$", "", s)
    s = re.sub(r"\s+", "", s)
    s = re.sub(r"[・(]\d{1,3}[)]?$", "", s)
    s = re.sub(r"^同系(対)?\d+", "", s)
    s = s[:12]
    s2 = re.sub(r"[A-Za-z]{4,}", "", s)
    s2 = re.sub(r"[・/\s]+$", "", s2)
    if s2 != s:
        s = s2
    if len(s) < 2:
        return ""
    if find_cn(s)[0]:
        return ""
    if SEQ_RE.search(s):
        return ""
    if "雑多" in s:
        return ""
    return s


def load():
    sm = json.loads(SM.read_text(encoding="utf-8"))
    done = json.loads(STATE.read_text(encoding="utf-8")) if STATE.is_file() else {}
    ledger = json.loads(MAPF.read_text(encoding="utf-8")) if MAPF.is_file() else {}
    return sm, done, ledger


def save(sm, done, ledger, tag):
    bak = SM.with_name("system_map.json.bak_repair_%s" % tag)
    if not bak.exists():
        bak.write_text(SM.read_text(encoding="utf-8"), encoding="utf-8")
    SM.write_text(json.dumps(sm, ensure_ascii=False), encoding="utf-8")
    STATE.write_text(json.dumps(done, ensure_ascii=False), encoding="utf-8")
    MAPF.write_text(json.dumps(ledger, ensure_ascii=False), encoding="utf-8")


def main():
    sm, done, ledger = load()
    leaves = {}
    for p, v in sm.items():
        leaves.setdefault(v, []).append(p)
    lc = Counter(sm.values())

    # ---------- Phase A: rename 残留連番/ASCII 葉（新名のみ = 衝突なし） ----------
    targets = [lv for lv in leaves
               if (SEQ_RE.search(lv.split("/")[-1]) or ASCII_RE.search(lv.split("/")[-1]))
               and lv not in done]
    print("PHASE_A targets=%d" % len(targets), flush=True)
    renamed = 0
    for lv in sorted(targets, key=lambda x: len(leaves[x]), reverse=True):
        titles = sorted(set(Path(p).stem.replace("_", " ").split(".md")[0] for p in leaves[lv]))
        titles = [t for t in titles if t][:24]
        parent = "/".join(lv.split("/")[:-1])
        existing = sorted(set(x.split("/")[-1] for x in leaves if x.startswith(parent + "/")))
        prompt = (
            "これは同人気スレ解析wikiの同一グループに属するページタイトルです。\n"
            "このグループを一言で表す『主体系名』を1つだけ提示してください。\n"
            "条件: 主題・系譜・作品群の名称として自然な短い日本語（12字以内）。"
            "連番（01・第一 等）禁止。「雑多」禁止。簡体字禁止。4文字以上の英語語禁止。\n"
            "提示済み既存グループ名と同名は不可: " + "、".join(existing[:24]) + "\n"
            "出力はグループ名のみ（説明不要）。\nタイトル:\n" + "\n".join(titles)
        )
        name = ""
        for attempt in range(5):
            try:
                out = call_llm(prompt, max_tokens=400)
                cand = clean_name(out or "")
                if cand and cand not in existing and parent + "/" + cand != lv:
                    name = cand
                    break
            except Exception as e:
                print("retry", lv, type(e).__name__, flush=True)
            time.sleep(5 * (2 ** attempt))
        if not name:
            print("SKIP_A(no name):", lv, flush=True)
            continue
        newlv = parent + "/" + name
        for p in leaves[lv]:
            sm[p] = newlv
        leaves[newlv] = leaves.pop(lv)
        lc[newlv] = lc.pop(lv)
        ledger[lv] = name
        done[lv] = "rename_v98"
        renamed += 1
        print("RENAME", lv, "->", newlv, flush=True)
    print("PHASE_A renamed=%d" % renamed, flush=True)

    # ---------- Phase B: 20 超葉の LLM グループ分割 ----------
    over = [lv for lv in leaves if lc[lv] > 20 and lv not in done]
    print("PHASE_B over=%d" % len(over), flush=True)
    split_done = 0
    for lv in over:
        pages = leaves[lv]
        byt = OrderedDict()
        for p in pages:
            t = Path(p).stem.replace("_", " ").split(".md")[0]
            byt.setdefault(t, []).append(p)
        titles = list(byt.keys())
        parent = "/".join(lv.split("/")[:-1])
        existing = sorted(set(x.split("/")[-1] for x in leaves if x.startswith(parent + "/")))
        prompt = (
            "wiki の同一グループ（%d タイトル）を主題の近いグループへ分割してください。\n"
            "条件: 各グループ 2〜20 タイトル・グループ名は日本語12字以内（連番/簡体字/4文字以上の英語/「雑多」禁止、既存名と同名禁止: %s）。\n"
            "各行 1 グループ、形式『グループ名|タイトル、タイトル…』。全タイトルを1回ずつどこかのグループへ。\n"
            "タイトル:\n" % (len(titles), "、".join(existing[:24])) + "\n".join(titles)
        )
        groups = None
        for attempt in range(4):
            try:
                out = call_llm(prompt, max_tokens=1400)
                g = {}
                for line in (out or "").splitlines():
                    if "|" not in line:
                        continue
                    nm, rest = line.split("|", 1)
                    nm = clean_name(nm)
                    if not nm:
                        continue
                    ts = [t.strip().strip("、,") for t in re.split(r"[、,，]", rest) if t.strip()]
                    g.setdefault(nm, []).extend(ts)
                if g:
                    groups = g
                    break
            except Exception as e:
                print("retryB", lv, type(e).__name__, flush=True)
            time.sleep(5 * (2 ** attempt))
        if groups is None:
            print("SKIP_B(parse):", lv, flush=True)
            continue
        # タイトル割り当ての決定論正規化（重複=初出・未知タイトルは最容量群へ）
        used = set()
        assign = OrderedDict()
        leftovers = []
        for nm, ts in groups.items():
            keep = []
            for t in ts:
                if t in byt and t not in used:
                    used.add(t)
                    keep.append(t)
            if keep:
                assign[nm] = keep
        for t in titles:
            if t not in used:
                leftovers.append(t)
        if leftovers:
            assign["細部記録"] = leftovers
        # 容量 2..20 収束（1 件群は容量ある群へ、20 超は機械分割）
        def fix_sizes(a):
            out2 = OrderedDict()
            overflow1 = []
            for nm, ts in a.items():
                while len(ts) > 20:
                    out2[nm] = ts[:20]
                    ts = ts[20:]
                    nm = nm + "補遺"
                if len(ts) == 1:
                    overflow1.append((nm, ts))
                elif ts:
                    out2[nm] = ts
            for nm, ts in overflow1:
                placed = False
                for k in out2:
                    if len(out2[k]) + len(ts) <= 20:
                        out2[k].extend(ts)
                        placed = True
                        break
                if not placed and out2:
                    k = min(out2, key=lambda x: len(out2[x]))
                    out2[k].extend(ts)
            return out2
        assign = fix_sizes(assign)
        # 名寄せ: 既存名衝突は新 suffix（存在確認付き）
        used_names = set(existing)
        final = OrderedDict()
        for nm, ts in assign.items():
            base = nm
            nm2 = base
            n = 2
            while nm2 in used_names and len(base) + 2 <= 12:
                nm2 = base + "資料" if n == 2 else base + "資料" + chr(ord('あ') + n - 2)
                n += 1
            if nm2 in used_names:
                nm2 = base + "の記録"
                n = 2
                while nm2 in used_names:
                    nm2 = base + "の記録" + chr(ord('あ') + n - 2)
                    n += 1
            used_names.add(nm2)
            final[nm2] = ts
        moved = 0
        for nm, ts in final.items():
            newlv = parent + "/" + nm
            for t in ts:
                for p in byt[t]:
                    sm[p] = newlv
                    moved += 1
            leaves[newlv] = leaves.get(newlv, []) + byt[ts[0]] * 0 + [p for t in ts for p in byt[t]]
        leaves.pop(lv, None)
        lc = Counter(sm.values())
        ledger[lv] = "split_v98:" + ",".join(final.keys())
        done[lv] = "split_v98"
        split_done += 1
        print("SPLIT", lv, "->", len(final), "leaves", "pages=", moved, flush=True)
    print("PHASE_B split=%d" % split_done, flush=True)

    save(sm, done, ledger, "v98")
    lc = Counter(sm.values())
    sizes = sorted(lc.values())
    seq = [k for k in lc if SEQ_RE.search(k.split("/")[-1])]
    asc = [k for k in lc if ASCII_RE.search(k.split("/")[-1])]
    print("REPAIR_SUMMARY pages=%d leaves=%d min=%d max=%d seq=%d ascii=%d"
          % (len(sm), len(lc), sizes[0], sizes[-1], len(seq), len(asc)), flush=True)
    if seq or asc or sizes[0] < 2 or sizes[-1] > 20:
        print("REPAIR_NOT_CLEAN", flush=True)
        sys.exit(1)
    print("REPAIR_CLEAN", flush=True)


if __name__ == "__main__":
    main()
