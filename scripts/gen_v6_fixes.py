# -*- coding: utf-8 -*-
"""v6 監査: 224 major 件へ fix 経路（L1/L2/L3）を LLM で導出する（Strata 直列・resume 対応）。

入力: system_index/v6_majors.json（id->cause）+ audit_sheet_v6_*.md（page/system/本文 260 字）。
出力: system_index/v6_fixes.jsonl（1 件 1 行、冪等 resume）→ 完走後 audit_v6_read_{1..5}.json を組立
      （major 行 = verdict/cause/fix、ok 行 = verdict ok）→ register_v12(YJ_REG_VER=v6) で機械検証登録。
基準: world frontmatter/主体世界追従・meta 創作=meta・葉=主体集団名（既存葉群への再配置優先）。"""
import json, re, sys, os, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_yuragi_l1_gen import call_llm

BASE = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi")
OUT = BASE / "system_index"
MAJ = OUT / "v6_majors.json"
FIXES = OUT / "v6_fixes.jsonl"
SM = OUT / "system_map.json"
WORLDS = ["キュトス世界", "言語魔術世界", "現代系", "メタ・コミュニティ", "横断・普遍"]
L1S = ["物語・文学", "メタ・創作活動", "人物", "神格・信仰", "地理・場所", "種族・生物", "組織・勢力",
       "技・武具", "魔術・科学の仕組み", "言語・文字", "概念・思想", "生活・文化", "世界観・宇宙論",
       "現象・出来事", "劇中文献", "劇中作品文", "物品・道具", "実世界参照・生活", "実世界参照・社会",
       "実世界参照・ゲーム", "実世界参照・芸能", "実世界参照・科学", "実世界参照・神話",
       "実世界参照・歴史・人物", "実世界参照・文学", "実世界参照・言語", "実世界参照・地理",
       "実世界参照・ブランド"]

def load_sheet_context():
    ctx = {}
    for sheet in sorted(OUT.glob("audit_sheet_v6_[0-9]*.md")):
        txt = sheet.read_text(encoding="utf-8", errors="ignore")
        blocks = re.split(r"^## ", txt, flags=re.M)[1:]
        for b in blocks:
            m = re.match(r"(\d{3})\s+(\S+)", b)
            if not m:
                continue
            rid = m.group(1)
            sysm = re.search(r"system:\s*(\S+)", b)
            body = "\n".join(b.splitlines()[2:])[:260]
            ctx[rid] = {"page": m.group(2), "system": sysm.group(1) if sysm else "", "body": body}
    return ctx

def leaves_by_l1():
    sm = json.loads(SM.read_text(encoding="utf-8"))
    out = {}
    from collections import Counter
    for page, path in sm.items():
        p = path.split("/")
        if len(p) == 3:
            out.setdefault(p[0], Counter())[p[2]] += 1
    return {k: [n for n, _ in c.most_common(60)] for k, c in out.items()}

def build_prompt(rid, item, cause, leafs):
    p0, l2, l3 = (item["system"].split("/") + ["", "", ""])[:3]
    leaf_list = leafs.get(p0, [])
    prompt = (
        "あなたは『ゆらぎの神話』解析台帳の体系分類監査の裁定者です。1 件のページ配置裁定を JSON 1 行で出力。\n"
        "規則:\n"
        "1. L2 世界は主体に追従: キュトス世界=主作品世界(キュトス/北帝国/猫と竜/大陸)、言語魔術世界=言理・絶対言語・悪魔地獄・紀神系、現代系=実在参照・ゆらぎ市・魔法少女きゆら・実況メタの現代脈、メタ・コミュニティ=作者の創作活動(設定文・販促・告知・雑談・実況遊び・劇中作品/作中文献・メタ議論)、横断・普遍=世界横断概念。\n"
        "2. 作者の設定文/販促/告知/雑談/創作実況=メタ・創作活動/メタ・コミュニティ へ(主要篇の記述は該当篇世界に従う)。\n"
        "3. L3 葉名は主体集団名(例: キュトス71姉妹・クロス家・リクシャマー帝国)。2..12字、連番(同系N/(N)/第N)・簡体字・雑多 禁止。既存の主体集団葉への再配置を最優先。\n"
        "4. L1 は節のまま据置可(内容の主体解決のため変更可)。L1 は列挙から:\n" + "、".join(L1S) + "\n"
        "5. L2 は列挙から: " + "、".join(WORLDS) + "\n"
        "既存の主要葉名(同節、優先使用):\n" + "、".join(leaf_list[:40]) + "\n"
        "判定原因コード: " + cause + "(L=葉が集合名/主体不一致, W=世界配置, M=メタ創作非meta, S=連番葉, P=プレースホルダ葉)\n"
        "対象ページ: " + item["page"] + "\n現在配置: " + item["system"] + "\n本文抜粋:\n" + item["body"] + "\n"
        '出力(JSON 1 行のみ): {"id":"' + rid + '","L1":"…","L2":"…","L3":"…"}'
    )
    return prompt

def parse_fix(text, rid):
    i = text.find("{")
    if i < 0:
        return None
    try:
        d, _ = json.JSONDecoder().raw_decode(text[i:])
    except Exception:
        s = text[i:]
        s = re.sub(r",\s*}", "}", s)
        try:
            d, _ = json.JSONDecoder().raw_decode(s)
        except Exception:
            return None
    if not all(k in d for k in ("L1", "L2", "L3")):
        return None
    return {"id": rid, "L1": str(d["L1"]).strip(), "L2": str(d["L2"]).strip(), "L3": str(d["L3"]).strip()}

def main():
    majors = json.loads(MAJ.read_text(encoding="utf-8"))
    ctx = load_sheet_context()
    leafs = leaves_by_l1()
    done = set()
    if FIXES.is_file():
        for line in FIXES.read_text(encoding="utf-8", errors="ignore").splitlines():
            try:
                done.add(json.loads(line)["id"])
            except Exception:
                pass
    todo = [k for k in sorted(majors) if k not in done]
    print("targets:", len(majors), "todo:", len(todo), flush=True)
    with open(FIXES, "a", encoding="utf-8") as fh:
        for i, rid in enumerate(todo):
            item = ctx.get(rid)
            if not item:
                continue
            ok = False
            for attempt in range(3):
                try:
                    txt = call_llm(build_prompt(rid, item, majors[rid]["cause"], leafs),
                                   max_tokens=900)
                    fix = parse_fix(txt, rid)
                except Exception as e:
                    fix = None
                    print("ERR", rid, str(e)[:80], flush=True)
                    time.sleep(5 * (2 ** attempt))
                if fix:
                    fix["cause"] = majors[rid]["cause"]
                    fh.write(json.dumps(fix, ensure_ascii=False) + "\n")
                    fh.flush()
                    ok = True
                    break
            if not ok:
                print("FAIL", rid, flush=True)
            if (i + 1) % 10 == 0:
                print("progress", i + 1, "/", len(todo), flush=True)
            time.sleep(1)
    print("=== GEN_V6_FIXES DONE ===", flush=True)

if __name__ == "__main__":
    main()
