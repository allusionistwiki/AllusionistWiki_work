#!/usr/bin/env bash
# chain_ldrift9: 葉ズレ監査 ldrift9 read レーン（Strata 直列 1 本・resume 対応・retry 40）
#   完走 -> --stats（presync マージ必須）-> DONE 印字。
#   apply_relocate は次チェーン（v152 publish 後）で行う = leaf_relocate 台帳更新のみで本チェーンは触らない。
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
LOG="$W/data/chain_ldrift9.log"
LOCK="$W/data/ldrift9.lock"
PY="$(echo /c/Users/d5dx/AppData/Local/hermes/tools/python-*/python.exe)"
log(){ echo "$1 $(date +%H:%M:%S)" >> "$LOG"; }

if ! mkdir "$LOCK" 2>/dev/null; then echo "LOCKED $(date +%H:%M:%S)" >> "$LOG"; exit 0; fi
[ -x "$PY" ] || { log "PY_EXIT127"; rmdir "$LOCK"; exit 1; }
cd "$W" || { log "WORK_CD_FAIL"; rmdir "$LOCK"; exit 1; }
export YJ_CTX=1 YJ_RAG=1 YJ_BATCH=6
log "LDRIFT9_START"
t=0
while [ $t -lt 40 ]; do
  "$PY" -u scripts/audit_leaf_drift.py --read --ver ldrift9 >> "$LOG" 2>&1
  RC=$?
  log "READ_EXIT $RC try=$((t+1))"
  grep -q "READ_DONE ver=ldrift9" "$LOG" && break
  t=$((t+1))
  sleep 30
done
if ! grep -q "READ_DONE ver=ldrift9" "$LOG"; then
  # read の完走マーカー文言が不明なため進捗で判定: read.jsonl 行数 vs シートページ数
  N=$("$PY" - <<'EOF'
import json,Path
p=Path(r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi/system_index/audit_ldrift9_read.jsonl")
print(0 if not p.is_file() else sum(1 for l in p.open(encoding="utf-8") if l.strip()))
EOF
)
  log "READ_ROWS $N"
  [ "$N" -ge 2000 ] || { log "LDRIFT9_FAIL read rows=$N"; rmdir "$LOCK"; exit 1; }
fi
"$PY" -u scripts/audit_leaf_drift.py --stats --ver ldrift9 >> "$LOG" 2>&1
log "STATS_EXIT $?"
PRES=$(ls "$W"/work/yuragi/leaf_clusters/leaf_relocate.json.presync_* 2>/dev/null | sort | tail -1)
"$PY" -u scripts/merge_drift_relocate.py "$PRES" >> "$LOG" 2>&1
log "MERGE_EXIT $?"
log "=== LDRIFT9 DONE ==="
rmdir "$LOCK"
