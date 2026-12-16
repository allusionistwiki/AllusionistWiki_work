#!/usr/bin/env bash
# chain_v152: v33 監査 500 件（lane1-5 Strata 直列・YJ_CTX/YJ_RAG 必須）
#   -> aggregate v33 -> V151 DONE 待ち（publish 併走禁止）->
#   apply_v30_majors(YJ_APPLY_VER=v33) -> publish 連鎖 ->
#   cn/html/linkfixx2/unres0/FM/leaf gate -> qbuild -> site push -> work push -> CI watch
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
LOG="$W/data/chain_v152.log"
LOCK="$W/data/v152.lock"
PY="$(echo /c/Users/d5dx/AppData/Local/hermes/tools/python-*/python.exe)"
GITID=(-c user.name=allusionistwiki -c user.email=allusionist.wiki@gmail.com)
log(){ echo "$1 $(date +%H:%M:%S)" >> "$LOG"; }

if ! mkdir "$LOCK" 2>/dev/null; then echo "LOCKED $(date +%H:%M:%S)" >> "$LOG"; exit 0; fi
[ -x "$PY" ] || { log "PY_EXIT127"; rmdir "$LOCK"; exit 1; }
NODE="$(command -v node)"
log "V152_START py=$PY node=$NODE"
cd "$W" || { log "WORK_CD_FAIL"; rmdir "$LOCK"; exit 1; }
export YJ_CTX=1 YJ_RAG=1 YJ_BATCH=6

# 1) v33 監査 lane1-5（resume 対応・Strata 直列）
for L in 1 2 3 4 5; do
  t=0
  while [ $t -lt 40 ]; do
    "$PY" -u scripts/audit_v27_lanes.py --lane "$L" --ver v33 >> "$LOG" 2>&1
    RC=$?
    log "AUDIT_LANE${L}_EXIT $RC try=$((t+1))"
    grep -q "AUDIT_LANE_DONE lane=$L" "$LOG" && break
    t=$((t+1))
    sleep 30
  done
done
grep -q "AUDIT_LANE_DONE lane=5" "$LOG" || { log "V152_FAIL audit"; rmdir "$LOCK"; exit 1; }

# 2) 集計
"$PY" -u scripts/aggregate_v27_verdicts.py --ver v33 >> "$LOG" 2>&1
RC=$?
log "AGG_EXIT $RC"
[ $RC -ne 0 ] && { log "V152_FAIL aggregate"; rmdir "$LOCK"; exit 1; }

# 3) publish 併走禁止: v151 完走待ち（最大 6 時間）
i=0
while [ $i -lt 180 ]; do
  grep -q "V151 DONE\|V151_FAIL" "$W/data/chain_v151.log" 2>/dev/null && break
  sleep 120; i=$((i+1))
done
grep -q "V151 DONE" "$W/data/chain_v151.log" 2>/dev/null || { log "V152_FAIL v151_not_done"; rmdir "$LOCK"; exit 1; }
rmdir "$W/data/v151.lock" 2>/dev/null
log "V151_CONVERGED"

# 4) v33 majors 適用
YJ_APPLY_VER=v33 "$PY" -u scripts/apply_v30_majors.py >> "$LOG" 2>&1
RC=$?
log "APPLY_EXIT $RC"
grep -q "APPLY_V30_CLEAN" "$LOG" || { log "V152_FAIL apply rc=$RC"; rmdir "$LOCK"; exit 1; }

# 5) publish 連鎖
cd "$W" || { log "WORK_CD_FAIL2"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/publish_yuragi_site.py >> "$LOG" 2>&1
RC=$?
log "PUBLISH_EXIT $RC"
[ $RC -ne 0 ] && { log "V152_FAIL publish"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/publish_newwiki_subjects.py >> "$LOG" 2>&1
log "SUBJ_PUBLISH_EXIT $?"

# 6) 恒久ゲート
"$PY" -u scripts/cn_sweep_yuragi.py >> "$LOG" 2>&1
RC=$?
log "CN_SWEEP_EXIT $RC"
[ $RC -ne 0 ] && { log "V152_FAIL cn_sweep"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/scan_html_balance.py >> "$LOG" 2>&1
RC=$?
log "HTML_BAL_EXIT $RC"
[ $RC -ne 0 ] && { log "V152_FAIL html_balance"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/linkfix_yuragi.py >> "$LOG" 2>&1
log "LINKFIX1_EXIT $?"
"$PY" -u scripts/linkfix_yuragi.py >> "$LOG" 2>&1
log "LINKFIX2_EXIT $?"
UNRES="$("$PY" -u scripts/scan_yuragi_unresolved.py 2>> "$LOG" | grep -o "unresolved=[0-9]*" | tail -1)"
log "UNRES $UNRES"
[ "$UNRES" = "unresolved=0" ] || { log "V152_FAIL unres ($UNRES)"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/check_yuragi_frontmatter.py >> "$LOG" 2>&1
RC=$?
log "FM_GATE_EXIT $RC"
[ $RC -ne 0 ] && { log "V152_FAIL frontmatter"; rmdir "$LOCK"; exit 1; }
EXP="$("$PY" -c "import json;print(len(json.load(open('work/yuragi/system_index/system_map.json',encoding='utf-8'))))")"
"$PY" -u scripts/check_leaf_gate.py "$EXP" >> "$LOG" 2>&1
RC=$?
grep -q "GATE_CLEAN" "$LOG" || { log "V152_FAIL leaf_gate rc=$RC"; rmdir "$LOCK"; exit 1; }
log "LEAF_GATE_CLEAN"

# 7) qbuild
QOUT="$W/data/chain_v152_qbuild.out"
cd "$S" || { log "SITE_CD_FAIL"; rmdir "$LOCK"; exit 1; }
rm -f .git/index.lock
"$NODE" quartz/bootstrap-cli.mjs build --output qi-build > "$QOUT" 2>&1
RC=$?
NFP=$(grep -c "Failed to process" "$QOUT" 2>/dev/null)
[ -z "$NFP" ] && NFP=0
log "QBUILD_EXIT $RC failed_to_process=$NFP"
[ $RC -ne 0 ] && { log "V152_FAIL qbuild"; rmdir "$LOCK"; exit 1; }
[ "$NFP" != "0" ] && { log "V152_FAIL qbuild_failedlines=$NFP"; rmdir "$LOCK"; exit 1; }

# 8) site commit/push
cd "$S" || { log "SITE_CD_FAIL"; rmdir "$LOCK"; exit 1; }
rm -f .git/index.lock
git add -A content 2>/dev/null
git add -A 2>/dev/null
git "${GITID[@]}" commit -q -m "system: v33 majors 全件適用（chain v152）" 2>&1 | tail -2 >> "$LOG"
SC=$?
SHA="$(git rev-parse HEAD)"
git pull --rebase -q origin main 2>&1 | tail -1 >> "$LOG"
git push -q origin main
SP=$?
log "SITE_COMMIT_EXIT $SC push=$SP sha=$SHA"
[ $SP -ne 0 ] && { log "V152_FAIL site_push"; rmdir "$LOCK"; exit 1; }

# 9) work commit/push
cd "$W" || { log "WORK_CD_FAIL3"; rmdir "$LOCK"; exit 1; }
rm -f .git/index.lock
git add -A 2>/dev/null
git "${GITID[@]}" commit -q -m "chain v152: v33 監査完結 majors apply（site=$SHA）" 2>&1 | tail -2 >> "$LOG"
git push -q origin main
log "WORK_PUSH_EXIT $?"

# 10) CI watch
"$PY" -u scripts/ci_watch.py allusionistwiki/YuragiWiki "$SHA" 60 120 >> "$LOG" 2>&1
CW=$?
[ $CW -ne 0 ] && { log "V152_FAIL ciwatch"; rmdir "$LOCK"; exit 1; }
log "=== V152 DONE site=$SHA ==="
