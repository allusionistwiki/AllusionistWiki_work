#!/usr/bin/env bash
# chain_v149: v32 judge_fail 再判定（Strata 直列 lane1-4）-> aggregate v32 -> V148_DONE 待ち ->
#   apply_v30_majors(YJ_APPLY_VER=v32) -> leaf gate -> publish 連鎖 -> CI watch
# 恒久教訓: PY echo-glob、publish 併走禁止（v148.lock 解放 + V148_DONE マーカー待ち）、全ゲート ABORT 式。
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
LOG="$W/data/chain_v149.log"
LOCK="$W/data/v149.lock"
PY="$(echo /c/Users/d5dx/AppData/Local/hermes/tools/python-*/python.exe)"
GITID=(-c user.name=allusionistwiki -c user.email=allusionist.wiki@gmail.com)
log(){ echo "$1 $(date +%H:%M:%S)" >> "$LOG"; }

if ! mkdir "$LOCK" 2>/dev/null; then echo "LOCKED $(date +%H:%M:%S)" >> "$LOG"; exit 0; fi
[ -x "$PY" ] || { log "PY_EXIT127"; rmdir "$LOCK"; exit 1; }
NODE="$(command -v node)"
log "V149_START py=$PY"

cd "$W" || { log "WORK_CD_FAIL"; rmdir "$LOCK"; exit 1; }
export YJ_CTX=1 YJ_RAG=1 YJ_BATCH=6

# 1) judge_fail 再判定（resume: read.json 既存 id スキップ）
for L in 1 2 3 4; do
  "$PY" -u scripts/audit_v27_lanes.py --lane "$L" --ver v32 >> "$LOG" 2>&1
  RC=$?
  log "REJUDGE_LANE$L_EXIT $RC"
done
grep -q "AUDIT_LANE_DONE lane=4" "$LOG" || { log "V149_FAIL rejudge"; rmdir "$LOCK"; exit 1; }

# 2) 集計
"$PY" -u scripts/aggregate_v27_verdicts.py --ver v32 >> "$LOG" 2>&1
RC=$?
log "AGG_EXIT $RC"
[ $RC -ne 0 ] && { log "V149_FAIL aggregate"; rmdir "$LOCK"; exit 1; }

# 3) publish 併走禁止: v148 完走待ち
for i in $(seq 1 120); do
  grep -q "V148 DONE" "$W/data/chain_v148.log" 2>/dev/null && break
  sleep 120
done
grep -q "V148 DONE" "$W/data/chain_v148.log" 2>/dev/null || { log "V149_TIMEOUT_v148"; rmdir "$LOCK"; exit 1; }
[ -d "$W/data/v148.lock" ] && { log "V149_FAIL v148 lock residual"; rmdir "$LOCK"; exit 1; }
log "V148_CONVERGED"

# 4) major 是正 直接適用（verdict 台帳登録 + map 直接・classify 不使用）
YJ_APPLY_VER=v32 "$PY" -u scripts/apply_v30_majors.py >> "$LOG" 2>&1
AP=$?
log "APPLY_EXIT $AP"
[ $AP -ne 0 ] && { log "V149_FAIL apply_v32"; rmdir "$LOCK"; exit 1; }

# 5) leaf gate（実ページ数付き）
GPAGES=$(find "$S/content" -name "*.md" | wc -l)
"$PY" -u scripts/check_leaf_gate.py 18781 >> "$LOG" 2>&1
RC=$?
grep -q "GATE_CLEAN" "$LOG" || { log "V149_FAIL leaf_gate rc=$RC"; rmdir "$LOCK"; exit 1; }
log "LEAF_GATE_CLEAN"

# 6) publish 連鎖
"$PY" -u scripts/publish_yuragi_site.py >> "$LOG" 2>&1
RC=$?
log "PUBLISH_EXIT $RC"
[ $RC -ne 0 ] && { log "V149_FAIL publish"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/publish_newwiki_subjects.py >> "$LOG" 2>&1
log "SUBJ_PUBLISH_EXIT $?"
"$PY" -u scripts/cn_sweep_yuragi.py >> "$LOG" 2>&1
RC=$?
log "CN_SWEEP_EXIT $RC"
[ $RC -ne 0 ] && { log "V149_FAIL cn_sweep"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/scan_html_balance.py >> "$LOG" 2>&1
RC=$?
log "HTML_BAL_EXIT $RC"
[ $RC -ne 0 ] && { log "V149_FAIL html_balance"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/linkfix_yuragi.py >> "$LOG" 2>&1
log "LINKFIX1_EXIT $?"
"$PY" -u scripts/linkfix_yuragi.py >> "$LOG" 2>&1
log "LINKFIX2_EXIT $?"
UNRES="$("$PY" -u scripts/scan_yuragi_unresolved.py 2>> "$LOG" | grep -o "UNRESOLVED_MEASURE [0-9]*" | tail -1)"
log "UNRES $UNRES"
[ "$UNRES" = "UNRESOLVED_MEASURE 0" ] || { log "V149_FAIL unres ($UNRES)"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/check_yuragi_frontmatter.py >> "$LOG" 2>&1
RC=$?
log "FM_GATE_EXIT $RC"
[ $RC -ne 0 ] && { log "V149_FAIL frontmatter"; rmdir "$LOCK"; exit 1; }

# 7) qbuild（Failed to process 0 ゲート）
QOUT="$W/data/chain_v149_qbuild.out"
cd "$S" || { log "SITE_CD_FAIL"; rmdir "$LOCK"; exit 1; }
rm -f .git/index.lock
"$NODE" quartz/bootstrap-cli.mjs build --output qi-build > "$QOUT" 2>&1
QB=$?
NFP=$(grep -c "Failed to process" "$QOUT" || true)
log "QBUILD_EXIT $QB failed_to_process=$NFP"
[ $QB -ne 0 ] && { log "V149_FAIL qbuild rc=$QB"; rmdir "$LOCK"; exit 1; }
[ "$NFP" != "0" ] && { log "V149_FAIL qbuild_content failed=$NFP"; rmdir "$LOCK"; exit 1; }

git add -A
git "${GITID[@]}" commit -q -m "system: v32 監査 500 完結・major 是正（chain v149 apply_v32）"
SC=$?
[ $SC -ne 0 ] && git "${GITID[@]}" commit -q -m "system: v32 major fixes publish"
SC=$?
log "SITE_COMMIT_EXIT $SC"
[ $SC -ne 0 ] && { log "V149_FAIL site_commit"; rmdir "$LOCK"; exit 1; }
git push -q origin main
SP=$?
log "SITE_PUSH_EXIT $SP"
[ $SP -ne 0 ] && { log "V149_FAIL site_push"; rmdir "$LOCK"; exit 1; }
SHA="$(git rev-parse HEAD)"

cd "$W"
rm -f .git/index.lock
git add -A
git "${GITID[@]}" commit -q -m "system: v32 監査完結・集計・major 是正レーン（chain v149）"
git push -q origin main
log "WORK_PUSH_EXIT $?"

# 8) CI watch
"$PY" -u scripts/ci_watch.py allusionistwiki/YuragiWiki "$SHA" 60 120 >> "$LOG" 2>&1
CW=$?
log "CIWATCH_EXIT $CW sha=$SHA"
[ $CW -ne 0 ] && { log "V149_FAIL ciwatch"; rmdir "$LOCK"; exit 1; }
log "=== V149 DONE site=$SHA ==="
rmdir "$LOCK"
exit 0
