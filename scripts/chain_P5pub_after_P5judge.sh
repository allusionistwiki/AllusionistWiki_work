#!/usr/bin/env bash
# chain_P5pub_after_P5judge: P5 判定完走検知 → Q 再生成（三台帳+Y）→ P3(works) → publish → linkfix×2 → site push
set -u
cd "C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
TARGET=3146
for i in $(seq 1 400); do
  N=$(wc -l < data/yuragi_worksjudge_p5_progress.txt 2>/dev/null || echo 0)
  if [ "$N" -ge "$TARGET" ]; then
    echo "[chain] P5 判定完走検知（$N）→ P3 生成"
    YJ_J="data/yuragi_works_judged_p5.jsonl" \
    YJ_OUT="work/yuragi/L1/runs/20261123T1500_l1works/works" \
    YJ_PROG="data/yuragi_p3_p5_progress.txt" \
    python scripts/gen_yuragi_works_p3.py >> data/log_chainP5pub.txt 2>&1
    echo "[chain] Q 再生成（三台帳+Lane Y）"
    python scripts/gen_yuragi_intra_pages.py >> data/log_chainP5pub.txt 2>&1
    echo "[chain] 索引再生成 R/S"
    python scripts/gen_yuragi_works_index_r.py >> data/log_chainP5pub.txt 2>&1
    python scripts/gen_yuragi_widx_s.py >> data/log_chainP5pub.txt 2>&1
    echo "[chain] publish"
    python scripts/publish_yuragi_site.py >> data/log_chainP5pub.txt 2>&1
    echo "[chain] linkfix"; python scripts/linkfix_yuragi.py >> data/log_chainP5pub.txt 2>&1
    echo "[chain] linkfix 2nd pass"; python scripts/linkfix_yuragi.py >> data/log_chainP5pub.txt 2>&1
    cd /c/Users/d5dx/Downloads/Code/YuragiWiki && git add -A && git commit -q -m "P5 統合: works 増分 + 作中实体 Q 三台帳再生成（M3 完走分+関連実体欄）索引込み" && git push -q origin HEAD && echo "[chain] site pushed $(git log --oneline -1)"
    exit 0
  fi
  sleep 180
done
echo "[chain] watch timeout — P5pub 未起動"
exit 1
