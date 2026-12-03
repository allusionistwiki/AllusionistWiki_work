#!/usr/bin/env bash
# chain_P5_after_M3: Lane M3 完走検知 → P5 判定（Strata 直列 workers=1・10件/呼）
set -u
cd "C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
TARGET=1278
for i in $(seq 1 360); do
  N=$(wc -l < data/yuragi_intra3_progress.txt 2>/dev/null || echo 0)
  if [ "$N" -ge "$TARGET" ]; then
    echo "[chain] M3 完走検知（$N）→ P5 判定起動"
    YJ_CANDS="data/yuragi_works_candidates_p5.json" \
    YJ_PROG="data/yuragi_worksjudge_p5_progress.txt" \
    YJ_OUTJ="data/yuragi_works_judged_p5.jsonl" \
    python scripts/judge_yuragi_works_candidates.py >> data/log_p5judge.txt 2>&1
    echo "[chain] P5 判定完走"
    exit 0
  fi
  sleep 180
done
echo "[chain] watch timeout — P5 未起動"
exit 1
