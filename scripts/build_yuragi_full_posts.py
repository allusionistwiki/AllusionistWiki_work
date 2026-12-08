"""full 面 原文全文版 生成（2026-12-08）。

目的: 各投稿から原文を辿れるようにする — 引用がスレッド一覧ではなく
投稿アンカーに直接飛ぶよう、unit ごとに原文全文を 100 件分頁ページで公開する。
  content/full/<uid>/index.md   概要（旧 flat full ページの概要節を継承）+ 投稿 1-100
  content/full/<uid>/p2.md      投稿 101-200
  ...
各投稿: `<a id="post-N"></a>## 投稿N（author・date）` + 原文逐語。
分頁 nav（前/次/全頁一覧）でスレッド内の流れを確認できる。
旧 flat `content/full/<uid>.md`（要約のみ・投稿なし）→ 概要節を index.md へ移植し削除。
冪等: 同一入力から毎回全面再生成（index.md 以外 pre-clean）。
"""
import json
import re
import unicodedata
from pathlib import Path

SITE = Path("C:/Users/d5dx/Downloads/Code/YuragiWiki")
RAW_BBS = SITE / "raw/bbs/jbbs"
CONTENT = SITE / "content"
LED = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi/L0/runs/20261117T2021_l0c")
PAGE_SIZE = 100
EXCLUDE = ["【NEW】", "【旧】", "【旧】（旧)", "ゆらぎの神話用語集"]  # 索引・用語集 unit（原文閲覧対象外）

SECTIONS = ["概要", "流れ", "主要な話題・設定", "注目投稿"]


def jl(p: Path):
    rows = []
    for l in p.read_bytes().decode("utf-8", "replace").splitlines():
        l = l.strip()
        if not l:
            continue
        try:
            r = json.loads(l)
        except json.JSONDecodeError:
            continue
        if r.get("_meta"):
            continue
        rows.append(r)
    return rows


def esc(s: str) -> str:
    return str(s).replace('"', "'").replace("\r", "").replace("\n", " ")


def summary_sections(md_text: str):
    """旧 flat full ページから frontmatter 後の H1 見出し + 指定節を抽出。"""
    out = []
    body = md_text
    m = re.match(r"^---.*?^---\s*\r?\n", body, re.S)
    if m:
        body = body[m.end():]
    lines = body.splitlines()
    keep, cur = [], None
    for ln in lines:
        if ln.startswith("## "):
            sec = ln[3:].strip()
            cur = sec if sec in SECTIONS else None
            if cur:
                keep.append(ln)
            continue
        if ln.startswith("# "):
            continue  # H1 タイトルは frontmatter title から再現
        if cur:
            keep.append(ln)
    return "\n".join(keep).strip()


def main():
    units = {}
    for l in (LED / "units.jsonl").read_bytes().decode("utf-8", "replace").splitlines():
        if not l.strip():
            continue
        r = json.loads(l)
        units[r["unit_id"]] = r
    n_pages = 0
    n_units = 0
    for uid, u in sorted(units.items()):
        rel = u.get("raw_path")
        if not rel:
            continue
        if any(x in rel for x in EXCLUDE):
            continue
        udir = RAW_BBS / Path(rel).parent
        sf = udir / "structured.jsonl"
        if not sf.is_file():
            continue
        rows = [r for r in jl(sf) if r.get("post_no") and r.get("body")]
        if not rows:
            continue
        rows.sort(key=lambda r: r["post_no"])
        title = esc(u.get("title") or uid)
        url = u.get("url", "")
        # 旧 flat 要約ページの概要節を継承
        old_flat = CONTENT / "full" / f"{uid}.md"
        summary = ""
        if old_flat.is_file():
            summary = summary_sections(old_flat.read_bytes().decode("utf-8", "replace"))
        # 全面掃除（index.md 以外の旧分頁を削除）
        udir_out = CONTENT / "full" / uid
        if udir_out.is_dir():
            for old in udir_out.glob("*.md"):
                old.unlink()
            udir_out.rmdir()
        if old_flat.is_file():
            old_flat.unlink()
        udir_out.mkdir(parents=True, exist_ok=True)
        chunks = [rows[i:i + PAGE_SIZE] for i in range(0, len(rows), PAGE_SIZE)]
        total = len(rows)
        max_no = rows[-1]["post_no"]
        for ci, chunk in enumerate(chunks):
            seg = "" if ci == 0 else f"/p{ci + 1}"
            page_title = f"{u.get('title', uid)} 原文 投稿{chunk[0]['post_no']}-{chunk[-1]['post_no']}"
            fm = [
                "---",
                f'title: "{esc(page_title)}"',
                f'unit: "{esc(uid)}"',
                f'url: "{esc(url)}"',
                "page: %d / %d" % (ci + 1, len(chunks)),
                "source: l0-structured",
                "run: build_yuragi_full_posts",
                "---",
            ]
            nav = " ・ ".join(
                ("[p%d](./%s)" % (k + 1, "" if k == 0 else f"p{k + 1}")) if k != ci
                else f"**p{k + 1}**"
                for k in range(len(chunks)))
            body = [
                "",
                f"# {esc(u.get('title', uid))}（原文全文版 p{ci + 1}/{len(chunks)}）",
                "",
                f"スレッド: [[units/{uid}|{uid} 版記事]] ／ 全 {total} 投稿（最終 #{max_no}）",
                "",
                nav,
                "",
            ]
            if ci == 0:
                if summary:
                    body.append(summary)
                    body.append("")
                body.append("## 原文（逐語・投稿順）")
                body.append("")
            for r in chunk:
                pno = r["post_no"]
                author = esc(r.get("author", ""))
                date = esc(r.get("date_raw", ""))
                txt = str(r["body"]).replace("\r\n", "\n").replace("\r", "\n").strip()
                body += [
                    '<a id="post-%d"></a>' % pno,
                    "",
                    f"### 投稿{pno}（{author}・{date}）",
                    "",
                    txt,
                    "",
                ]
            prev_p = "" if ci == 0 else ("index.md" if ci == 1 else f"p{ci}.md")
            nxt_p = f"p{ci + 2}.md" if ci + 1 < len(chunks) else ""
            foot = ["", "---", ""]
            links = []
            if prev_p:
                links.append(f"[← 前の {PAGE_SIZE} 件](./{prev_p})")
            if nxt_p:
                links.append(f"[次の {PAGE_SIZE} 件 →](./{nxt_p})")
            if links:
                foot.append(" ・ ".join(links))
                foot.append("")
            foot.append(f"→ [[units/{uid}|スレッド概要（解説・流れ）]]")
            foot.append(f"→ 外部元サイト: {url}")
            (udir_out / ("index.md" if ci == 0 else f"p{ci + 1}.md")).write_text(
                "\n".join(fm + body + foot), encoding="utf-8")
            n_pages += 1
        n_units += 1
    print(f"FULLPOSTS units={n_units} pages={n_pages}")
    # frontmatter 全件パースゲート
    import yaml
    bad = 0
    for p in (CONTENT / "full").rglob("*.md"):
        t = p.read_bytes().decode("utf-8", "replace")
        m = re.match(r"^---\r?\n(.*?)^---", t, re.S | re.M)
        if not m:
            bad += 1
            continue
        try:
            yaml.safe_load(m.group(1))
        except Exception:
            bad += 1
            print("BAD_FM", p)
    print(f"FM_GATE bad={bad}")


if __name__ == "__main__":
    main()
