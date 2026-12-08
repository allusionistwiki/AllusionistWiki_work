#!/usr/bin/env python3
# -*- python -*-
"""cluster_yuragi_system_leaves.py — 同系N 残余葉の主体系帰納クラスタリングレーン
  system_map の L3 が「同系*」のページを (L1,L2) 単位で束ね直し、
  LLM が共通主体のグループ名（2〜12字の意味表記）を生成する。
  台帳: work/yuragi/system_index/leaf_clusters/<unit>/b<idx>.json（追記・再開対応）
  規則: 1グループ2件以上。連番・「雑多」「未分類」等の無意味名は禁止。既存グループ名の再利用優先。
"""
import json, re, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/scripts")
from build_yuragi_l1_gen import call_llm
try:
    from cn_gate import find_cn as _find_cn
    def find_cn(s):
        return bool(_find_cn(s)[0])
except Exception:
    def find_cn(s):
        pat = re.compile(r"[的实网时长门话语们这进行学习科学关系社会经济运动听说读写让样国军书买卖金钱东西同志同学老师学生医院医生电话电脑手机电视电影电脑软件网络信息数据研究分析设计建设计划方案组织党委会会议讲话报告通知情况问题办法方法措施要求需求项目目标战略理论思想观念认识了解解决处理发挥利用采用使用采取进行形成实现达到满足提供支持帮助指导辅导培训教育培养吸引发展进步提高改善完善加强扩大增加减少分析调查检查考核评价总结估计计算统计比较对照对应针对关于对于由于因此所以以及并且或者但是然而虽然如果因为所以]")
        return bool(pat.search(s))

W = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
CONTENT = Path("C:/Users/d5dx/Downloads/Code/YuragiWiki/content")
SYSMAP = W / "work/yuragi/system_index/system_map.json"
OUTDIR = W / "work/yuragi/system_index/leaf_clusters"
OUTDIR.mkdir(parents=True, exist_ok=True)

BATCH = 24
EXCERPT = 240

PROMPT_HEAD = """あなたは『ゆらぎの神話』の神話体系を整理する編集者です。以下のページを主体グループ（同一の中心主体を共有するページの集団）に分類してください。

分類規則:
- 主体グループ = 中心となる語彙系譜（特定の人物と系譜、神格群、地名一族、武具群、作品世界、ゲーム要素、ブランド、学術テーマ、芸術ジャンル、生活テーマ等）を共有するページの集団。
- グループ名は2〜12字の、その共通主体を表す名前とする（例「アルセス」「キュトス71姉妹」「魔法少女きゆら」「TCG要素」「臨床医学」「数秘術」「オペラ文学」）。数字だけの名前、「雑多」「未分類」「同系」「その他」など意味をを持たない名前は禁止。
- 各グループは2件以上のページを含むこと。1件しか該当しないページは、主题が最も近いグループへ入れること。
- 既存グループ名リストにある名前は優先的に再利用する。しっくりくる既存群がないページだけ新しい名前を付ける。
- 日本語のみ使用する（中国語文字を使わない）。

出力形式（1グループ1行・他出力不要）:
グループ名|通し番号,通し番号,...

"""

def call_with_retry(prompt, tries=5):
    for i in range(tries):
        try:
            out = call_llm(prompt)
            if out and out.strip():
                return out
        except Exception as e:
            print("  llm retry", i, repr(e)[:90], flush=True)
        time.sleep(5 * (2 ** i))
    return ""

def body_excerpt(s, n=EXCERPT):
    b = re.sub(r"^---.*?---", "", s, count=1, flags=re.S)
    b = re.sub(r"\s+", " ", b.strip())
    return b[:n]

def main():
    sysmap = json.loads(SYSMAP.read_text(encoding="utf-8"))
    anon = {}
    for p, v in sysmap.items():
        parts = v.split("/")
        if len(parts) < 3:
            continue
        l3 = re.sub(r"・\d+$", "", parts[2])
        if not l3.startswith("同系"):
            continue
        unit = parts[0] + "__" + parts[1]
        anon.setdefault(unit, []).append(p)
    for unit in anon:
        anon[unit].sort()

    total_units = len(anon)
    total_pages = sum(len(v) for v in anon.values())
    print("units:", total_units, "anon pages:", total_pages, flush=True)

    done_units = 0
    for unit in sorted(anon):
        pages = anon[unit]
        udir = OUTDIR / unit
        udir.mkdir(parents=True, exist_ok=True)
        nbatch = (len(pages) + BATCH - 1) // BATCH
        # existing group names in this unit (named leaves + past clusters)
        names = set()
        for p, v in sysmap.items():
            vv = v.split("/")
            if len(vv) == 3 and (vv[0] + "__" + vv[1]) == unit:
                nm = re.sub(r"・\d+$", "", vv[2])
                if not nm.startswith("同系"):
                    names.add(nm)
        for fp in udir.glob("b*.json"):
            try:
                dat = json.loads(fp.read_text(encoding="utf-8"))
                for g in dat.get("groups", []):
                    names.add(g["name"])
            except Exception:
                pass
        unit_ok = True
        for bi in range(nbatch):
            fp = udir / ("b%03d.json" % bi)
            if fp.is_file():
                try:
                    json.loads(fp.read_text(encoding="utf-8"))
                    continue
                except Exception:
                    pass
            chunk = pages[bi*BATCH:(bi+1)*BATCH]
            lines = []
            for i, rel in enumerate(chunk):
                f = CONTENT / rel
                body = ""
                if f.is_file():
                    body = body_excerpt(f.read_text(encoding="utf-8"))
                title = rel.rsplit("/", 1)[-1].rsplit(".", 1)[0]
                lines.append("%d|%s|%s" % (i + 1, title, body[:EXCERPT]))
            name_list = "、".join(sorted(names)[:80]) if names else "（なし）"
            prompt = (PROMPT_HEAD + "既存グループ名リスト:\n" + name_list +
                      "\n\n対象ページ（番号|題名|概要）:\n" + "\n".join(lines) + "\n")
            out = call_with_retry(prompt)
            groups = []
            for ln in out.splitlines():
                ln = ln.strip()
                if "|" not in ln:
                    continue
                nm, _, nums = ln.partition("|")
                nm = nm.strip().strip("グループ名:").strip("：").strip()
                if not nm or nm.startswith("同系") or len(nm) > 24:
                    continue
                if find_cn(nm):
                    continue
                ids = [int(x) for x in re.findall(r"\d+", nums)]
                ids = [i for i in ids if 1 <= i <= len(chunk)]
                if len(ids) < 1:
                    continue
                groups.append({"name": nm, "pages": [chunk[i-1] for i in ids]})
            unassigned = [rel for rel in chunk if not any(
                rel in g["pages"] for g in groups)]
            payload = {"unit": unit, "batch": bi, "ok": bool(groups),
                       "groups": groups, "unassigned": unassigned}
            fp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
            if not groups:
                unit_ok = False
                print("batch failed", unit, bi, flush=True)
        if unit_ok:
            done_units += 1
        print("unit done:", unit, "pages:", len(pages), "batches:", nbatch, flush=True)
    print("CLUSTER_LEAVES_DONE units:", done_units, "/", total_units, flush=True)

if __name__ == "__main__":
    main()
