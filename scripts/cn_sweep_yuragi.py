#!/usr/bin/env python
# 恒久 2026-12-16 (t32): YuragiWiki 公開面 CN 駆逐 sweep（chain 恒久ゲート）。
# 真因実測: 类型 ラベル supply leak — publish 末尾 sweep の「後」に供給される
# Lane（works P3 ヘッダ注入・subjects supply・追記セクション）は publish 内 sweep を
# 通過しないため、全供給完走後にこの sweep を走らせてから CN_GATE を測る。
# 対象: site content 全面（publish 層別と同じ: 原文逐語層は CN2JP 置換のみ・prose 層は
# 引用「」内保護+除去）+ 供給 run ファイル（*_l1works/*_l1en 等、置換のみ）。
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cn_gate import jp_fix, find_cn

SITE = Path(r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
CONTENT = SITE / "content"
VERB = ("full/", "old/", "units/", "free/", "flicker/")
RUNS = Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi/L1/runs")
RUN_SUFFIX = ("_l1works", "_l1en", "_l1k5", "_l1k6", "_l1widx")


def layer(p: Path) -> bool:
    rel = p.relative_to(CONTENT).as_posix()
    t0 = p.read_text(encoding="utf-8", errors="replace")
    if rel.startswith(VERB):
        t1 = jp_fix(t0, drop_nonjis=False)
    else:
        parts = t0.split("「")
        t1 = jp_fix(parts[0], drop_nonjis=True)
        for seg in parts[1:]:
            close = seg.find("」")
            if close < 0:
                t1 += "「" + jp_fix(seg, drop_nonjis=True)
            else:
                t1 += "「" + jp_fix(seg[:close], drop_nonjis=False) + jp_fix(seg[close:], drop_nonjis=True)
    if t1 != t0:
        p.write_text(t1, encoding="utf-8", newline="")
        return True
    return False


def main():
    n_run = 0
    for rd in RUNS.iterdir():
        if not rd.is_dir() or not rd.name.endswith(RUN_SUFFIX):
            continue
        for p in rd.rglob("*.md"):
            t0 = p.read_text(encoding="utf-8", errors="replace")
            t1 = jp_fix(t0, drop_nonjis=False)
            if t1 != t0:
                p.write_text(t1, encoding="utf-8", newline="")
                n_run += 1
    n_site = 0
    for p in CONTENT.rglob("*.md"):
        n_site += layer(p)
    # 恒久 2026-12-16 (t32): 非逐語面の素の html コメントマーカー駆逐（esbuild html deadlock 防御、
    # CI run 49590575052 実測）。逐語層（full/old/units/free/flicker）は触らない。
    for p in CONTENT.rglob("*.md"):
        rel = p.relative_to(CONTENT).as_posix()
        if rel.startswith(VERB):
            continue
        t0 = p.read_text(encoding="utf-8", errors="replace")
        if "<!--" in t0 or "-->" in t0:
            p.write_text(t0.replace("<!--", "").replace("-->", ""), encoding="utf-8", newline="")
            n_site += 1
    # 再測定（公開面 CN 0 保証・chain の CN_GATE と同一ゲート）
    bad = 0
    for p in CONTENT.rglob("*.md"):
        rel = p.relative_to(CONTENT).as_posix()
        if rel.startswith(VERB):
            continue
        cn, warn = find_cn(p.read_text(encoding="utf-8", errors="replace"))
        if cn:
            bad += 1
    print(f"CN_SWEEP runs_fixed={n_run} site_fixed={n_site} cn_gate_bad={bad}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
