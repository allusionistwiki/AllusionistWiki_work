#!/usr/bin/env bash
# chain_v151: v32 judge_fail 46 再判定（Strata 直列 lane1-4・resume=judge_fail 行除去済み）
#   -> aggregate v32（シート page backfill 恒久済み）-> V150_DONE 待ち ->
#   apply_v30_majors(YJ_APPLY_VER=v32: 全 major page 補完分適用) -> publish 連鎖 ->
#   cn/html/linkfixx2/unres0/FM/leaf gate -> qbuild -> site push -> work push -> CI watch
# 恒久教訓準拠: PY echo-glob、publish 併走禁止、全ゲート ABORT 式、lock 残留除去、chain 単一起動。
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
LOG="$W/data/chain_v151.log"
LOCK="$W/data/v151.lock"
PY="$(echo /c/Users/d5dx/AppData/Local/hermes/tools/python-*/python.exe)"
GITID=(-c user.name=allusionistwiki -c user.email=allusionist.wiki@gmail.com)
log(){ echo "$1 $(date +%H:%M:%S)" >> "$LOG"; }

if ! mkdir "$LOCK" 2>/dev/null; then echo "LOCKED $(date +%H:%M:%S)" >> "$LOG"; exit 0; fi
[ -x "$PY" ] || { log "PY_EXIT127"; rmdir "$LOCK"; exit 1; }
NODE="$(command -v node)"
log "V151_START py=$PY node=$NODE"
cd "$W" || { log "WORK_CD_FAIL"; rmdir "$LOCK"; exit 1; }
export YJ_CTX=1 YJ_RAG=1 YJ_BATCH=6

# 1) judge_fail 再判定（read.json から judge_fail 行除去済み -> resume が該当 id のみ再実行）
for L in 1 2 3 4; do
  t=0
  while [ $t -lt 40 ]; do
    "$PY" -u scripts/audit_v27_lanes.py --lane "$L" --ver v32 >> "$LOG" 2>&1
    RC=$?
    log "REJUDGE_LANE${L}_EXIT $RC try=$((t+1))"
    grep -q "AUDIT_LANE_DONE lane=$L" "$LOG" && break
    t=$((t+1))
    sleep 30
  done
done
grep -q "AUDIT_LANE_DONE lane=4" "$LOG" || { log "V151_FAIL rejudge"; rmdir "$LOCK"; exit 1; }

# 2) 集計（シート page backfill 恒久パッチ済み）
"$PY" -u scripts/aggregate_v27_verdicts.py --ver v32 >> "$LOG" 2>&1
RC=$?
log "AGG_EXIT $RC"
[ $RC -ne 0 ] && { log "V151_FAIL aggregate"; rmdir "$LOCK"; exit 1; }

# 3) publish 併走禁止: v150 完走待ち（最大 5 時間）
i=0
while [ $i -lt 150 ]; do
  grep -q "V150 DONE\|V150_FAIL" "$W/data/chain_v150.log" 2>/dev/null && break
  sleep 120; i=$((i+1))
done
grep -q "V150 DONE" "$W/data/chain_v150.log" 2>/dev/null || { log "V151_FAIL v150_not_done"; rmdir "$LOCK"; exit 1; }
rmdir "$W/data/v150.lock" 2>/dev/null
log "V150_CONVERGED"

# 4) v32 majors 全件適用（page 補完済み summary）
YJ_APPLY_VER=v32 "$PY" -u scripts/apply_v30_majors.py >> "$LOG" 2>&1
RC=$?
log "APPLY_EXIT $RC"
grep -q "APPLY_V30_CLEAN" "$LOG" || { log "V151_FAIL apply rc=$RC"; rmdir "$LOCK"; exit 1; }

# 5) publish 連鎖
cd "$W" || { log "WORK_CD_FAIL2"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/publish_yuragi_site.py >> "$LOG" 2>&1
RC=$?
log "PUBLISH_EXIT $RC"
[ $RC -ne 0 ] && { log "V151_FAIL publish"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/publish_newwiki_subjects.py >> "$LOG" 2>&1
log "SUBJ_PUBLISH_EXIT $?"

# 6) 恒久ゲート
"$PY" -u scripts/cn_sweep_yuragi.py >> "$LOG" 2>&1
RC=$?
log "CN_SWEEP_EXIT $RC"
[ $RC -ne 0 ] && { log "V151_FAIL cn_sweep"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/scan_html_balance.py >> "$LOG" 2>&1
RC=$?
log "HTML_BAL_EXIT $RC"
[ $RC -ne 0 ] && { log "V151_FAIL html_balance"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/linkfix_yuragi.py >> "$LOG" 2>&1
log "LINKFIX1_EXIT $?"
"$PY" -u scripts/linkfix_yuragi.py >> "$LOG" 2>&1
log "LINKFIX2_EXIT $?"
UNRES="$("$PY" -u scripts/scan_yuragi_unresolved.py 2>> "$LOG" | grep -o "unresolved=[0-9]*" | tail -1)"
log "UNRES $UNRES"
[ "$UNRES" = "unresolved=0" ] || { log "V151_FAIL unres ($UNRES)"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/check_yuragi_frontmatter.py >> "$LOG" 2>&1
RC=$?
log "FM_GATE_EXIT $RC"
[ $RC -ne 0 ] && { log "V151_FAIL frontmatter"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/check_leaf_gate.py 18781 >> "$LOG" 2>&1
RC=$?
grep -q "GATE_CLEAN" "$LOG" || { log "V151_FAIL leaf_gate rc=$RC"; rmdir "$LOCK"; exit 1; }
log "LEAF_GATE_CLEAN"

# 7) qbuild（Failed to process 0 ゲート）
QOUT="$W/data/chain_v151_qbuild.out"
cd "$S" || { log "SITE_CD_FAIL"; rmdir "$LOCK"; exit 1; }
rm -f .git/index.lock
"$NODE" quartz/bootstrap-cli.mjs build --output qi-build > "$QOUT" 2>&1
RC=$?
NFP=$(grep -c "Failed to process" "$QOUT" 2>/dev/null)
[ -z "$NFP" ] && NFP=0
log "QBUILD_EXIT $RC failed_to_process=$NFP"
[ $RC -ne 0 ] && { log "V151_FAIL qbuild"; rmdir "$LOCK"; exit 1; }
[ "$NFP" != "0" ] && { log "V151_FAIL qbuild_failedlines=$NFP"; rmdir "$LOCK"; exit 1; }

# 8) site commit/push
cd "$S" || { log "SITE_CD_FAIL"; rmdir "$LOCK"; exit 1; }
rm -f .git/index.lock
git add -A content 2>/dev/null
git add -A 2>/dev/null
git "${GITID[@]}" commit -q -m "system: v32 majors 全件適用 + judge_fail 46 再判定（chain v151）" 2>&1 | tail -2 >> "$LOG"
SC=$?
SHA="$(git rev-parse HEAD)"
git pull --rebase -q origin main 2>&1 | tail -1 >> "$LOG"
git push -q origin main
SP=$?
log "SITE_COMMIT_EXIT $SC push=$SP sha=$SHA"
[ $SP -ne 0 ] && { log "V151_FAIL site_push"; rmdir "$LOCK"; exit 1; }

# 9) work commit/push
cd "$W" || { log "WORK_CD_FAIL3"; rmdir "$LOCK"; exit 1; }
rm -f .git/index.lock
git add -A 2>/dev/null
git "${GITID[@]}" commit -q -m "chain v151: v32 完結 majors apply（site=$SHA）" 2>&1 | tail -2 >> "$LOG"
git push -q origin main
log "WORK_PUSH_EXIT $?"

# 10) CI watch
"$PY" -u scripts/ci_watch.py allusionistwiki/YuragiWiki "$SHA" 60 120 >> "$LOG" 2>&1
CW=$?
[ $CW -ne 0 ] && { log "V151_FAIL ciwatch"; rmdir "$LOCK"; exit 1; }
log "=== V151 DONE site=$SHA ==="
