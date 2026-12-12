# -*- coding: utf-8 -*-
"""v70: 連番 leaf（同系N/同系対N/主体系・01 型）を LLM で主体系名称へ rename。
system_map.json の leaf 末尾名のみ書換（構造・件数不変 = gate 維持）。
台帳: leaf_clusters/seq_rename.json（old->new）+ 冪等 flag seq_rename_state.json。"""
import json, re, sys, os, time
from pathlib import Path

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
GEN_RE = re.compile(r"断片$|定義$|体系$|集団$|用語集|関連$|雑談|バケット|前スレ|創作主体|無題群|設定群|カテゴリ|未分類|その他|群$|一覧$|まとめ$|一般論")
EXTRA = re.compile(os.environ.get("YJ_SEQ_EXTRA", "") or "(?!x)x")
RELAX = bool(os.environ.get("YJ_SEQ_RELAX"))
ALLOWED = {"物語・文学", "人物", "神格・信仰", "地理・場所", "種族・生物", "組織・勢力",
           "技・武具", "魔術・科学の仕組み", "言語・文字", "概念・思想", "生活・文化",
           "世界観・宇宙論", "宇宙論・創世", "現象・出来事", "劇中文献", "劇中作品文",
           "メタ・創作活動", "実世界参照・生活", "実世界参照・社会", "実世界参照・ゲーム",
           "実世界参照・芸能", "実世界参照・科学", "実世界参照・神話", "実世界参照・歴史・人物"}


def clean_name(s: str) -> str:
    s = s.strip().strip('"""\'').strip()
    s = re.sub(r"^[-\s]*(名前|名称|グループ名|主体系名)[：:]\s*", "", s)
    s = s.splitlines()[0] if s.strip() else ""
    s = s.strip().strip('"""\'').strip()
    s = re.sub(r"[。．]$", "", s)
    s = re.sub(r"\s+", "", s)
    # 連番・接尾除去
    s = re.sub(r"[・(]\d{1,3}[)]?$", "", s)
    s = re.sub(r"^同系(対)?\d+", "", s)
    s = s[:20]
    # 英語語（4 字以上の ASCII 連続）を葉名から除去・除去後に弱すぎたら棄却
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


def main():
    sm = json.loads(SM.read_text(encoding="utf-8"))
    done = {}
    if STATE.is_file():
        done = json.loads(STATE.read_text(encoding="utf-8"))
    leaves = {}
    for p, v in sm.items():
        leaves.setdefault(v, []).append(p)
    targets = [lv for lv in leaves if (SEQ_RE.search(lv.split("/")[-1]) or (os.environ.get("YJ_SEQ_EXTRA") and (GEN_RE.search(lv.split("/")[-1]) or EXTRA.search(lv.split("/")[-1])))) and lv not in done]
    print("SEQ LEAVES TODO:", len(targets), flush=True)
    renamed = 0
    for lv in sorted(targets, key=lambda x: len(leaves[x]), reverse=bool(os.environ.get("YJ_SEQ_DESC"))):
        titles = sorted(set(Path(p).stem.replace("_", " ").split(".md")[0] for p in leaves[lv]))
        titles = [t for t in titles if t][:24]
        parent = "/".join(lv.split("/")[:-1])
        existing = sorted(set(x.split("/")[-1] for x in leaves if x.startswith(parent + "/")))
        prompt = (
            "これは同人気スレ解析wikiの同一グループに属するページタイトルです。\n"
            "このグループを一言で表す『主体系名』を1つだけ提示してください。\n"
            "条件: 主題・系譜・作品群の名称として自然な短い日本語（12字以内）。"
            "連番（01・第一 等）禁止。「雑多」禁止。簡体字禁止。"
            + ("" if RELAX else "既存グループ名と同名は不可: " + "、".join(existing[:20]) + "\n")
            + "出力はグループ名のみ（説明不要）。\nタイトル:\n" + "\n".join(titles)
        )
        name = ""
        for attempt in range(4):
            try:
                out = call_llm(prompt, max_tokens=400)
                cand = clean_name(out or "")
                if cand and (RELAX or cand not in existing):
                    name = cand
                    break
            except Exception as e:
                print("retry", lv, type(e).__name__, flush=True)
            time.sleep(5 * (2 ** attempt))
        if not name:
            print("SKIP(no name):", lv, flush=True)
            continue
        newlv = parent + "/" + name
        if newlv in leaves and len(leaves[newlv]) + len(leaves[lv]) > 20:
            print("SKIP(collision20):", lv, "->", newlv, flush=True)
            continue
        for p in leaves[lv]:
            sm[p] = newlv
        leaves.setdefault(newlv, []).extend(leaves.pop(lv))
        done[lv] = newlv
        renamed += 1
        print("RENAME", lv, "->", newlv, flush=True)
        STATE.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
        SM.write_text(json.dumps(sm, ensure_ascii=False, indent=1), encoding="utf-8")
        MAPF.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(1)
    # final verify
    lc = {}
    for v in sm.values():
        lc[v] = lc.get(v, 0) + 1
    seq_left = [k for k in lc if SEQ_RE.search(k.split("/")[-1])]
    print("DONE renamed:", renamed, "seq_left:", len(seq_left),
          "min:", min(lc.values()), "max:", max(lc.values()), flush=True)
    for k in seq_left[:20]:
        print("LEFT", k, flush=True)
    print("=== SEQ_RENAME DONE ===", flush=True)


if __name__ == "__main__":
    main()
