#!/usr/bin/env bash
# chain_v148: noq クリーン再建 -> det defs -> 全面 supplement -> publish -> cn sweep -> html 均衡ゲート
#   -> linkfix x2 -> unres0 -> frontmatter -> leaf gate -> qbuild(Failed to process 0) -> site push -> work push -> CI watch
# 恒久教訓準拠: PY は echo-glob、lock 残留除去、publish 完走後に git add、html/CN/FM ゲート全部 ABORT 式。
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
LOG="$W/data/chain_v148.log"
LOCK="$W/data/v148.lock"
STALE="$W/data/nw_noq.lock"
PY="$(echo /c/Users/d5dx/AppData/Local/hermes/tools/python-*/python.exe)"
GITID=(-c user.name=allusionistwiki -c user.email=allusionist.wiki@gmail.com)
log(){ echo "$1 $(date +%H:%M:%S)" >> "$LOG"; }

[ -d "$STALE" ] && rmdir "$STALE" 2>/dev/null
if ! mkdir "$LOCK" 2>/dev/null; then echo "LOCKED $(date +%H:%M:%S)" >> "$LOG"; exit 0; fi
[ -x "$PY" ] || { log "PY_EXIT127"; rmdir "$LOCK"; exit 1; }
NODE="$(command -v node)"
log "V148_START py=$PY node=$NODE"

cd "$W" || { log "WORK_CD_FAIL"; rmdir "$LOCK"; exit 1; }

# 1) subject pages クリーン再建（l0_quotes 供給・決定論・latest.txt 自動差替）
"$PY" -u scripts/build_newwiki_subject_pages.py >> "$LOG" 2>&1
RC=$?
grep -q "SUBJECT_PAGES_DONE" "$LOG" || { log "V148_FAIL rebuild rc=$RC"; rmdir "$LOCK"; exit 1; }
log "REBUILD_EXIT $RC"

# 2) 決定論定義組立（latest run 上）+ latest.txt 差替
DETRID="$(date +%Y%m%dT%H%M)_l1det2"
YJ_DET_RUN="$DETRID" "$PY" -u scripts/build_subject_defs_deterministic.py >> "$LOG" 2>&1
RC=$?
grep -q "DET_DONE" "$LOG" || { log "V148_FAIL det rc=$RC"; rmdir "$LOCK"; exit 1; }
echo -n "$DETRID" > "$W/work/yuragi/newwiki/subject_pages/latest.txt"
log "DET_DONE run=$DETRID"

# 3) 全面 supplement（site 不在頁の決定論定義を同梱・latest.txt 差替）
"$PY" -u scripts/build_subject_defs_supplement_full.py >> "$LOG" 2>&1
RC=$?
grep -q "SUPPF_WRITTEN" "$LOG" || { log "V148_FAIL suppf rc=$RC"; rmdir "$LOCK"; exit 1; }
log "SUPPF_EXIT $RC"

# 4) publish 連鎖
"$PY" -u scripts/publish_yuragi_site.py >> "$LOG" 2>&1
RC=$?
log "PUBLISH_EXIT $RC"
[ $RC -ne 0 ] && { log "V148_FAIL publish"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/publish_newwiki_subjects.py >> "$LOG" 2>&1
log "SUBJ_PUBLISH_EXIT $?"

# 5) 恒久ゲート: CN sweep（exit!=0 で ABORT）→ html 均衡 → linkfix x2 → unres0 → FM → leaf gate
"$PY" -u scripts/cn_sweep_yuragi.py >> "$LOG" 2>&1
RC=$?
log "CN_SWEEP_EXIT $RC"
[ $RC -ne 0 ] && { log "V148_FAIL cn_sweep"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/scan_html_balance.py >> "$LOG" 2>&1
RC=$?
log "HTML_BAL_EXIT $RC"
[ $RC -ne 0 ] && { log "V148_FAIL html_balance"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/linkfix_yuragi.py >> "$LOG" 2>&1
log "LINKFIX1_EXIT $?"
"$PY" -u scripts/linkfix_yuragi.py >> "$LOG" 2>&1
log "LINKFIX2_EXIT $?"
UNRES="$("$PY" -u scripts/scan_yuragi_unresolved.py 2>> "$LOG" | grep -o "UNRESOLVED_MEASURE [0-9]*" | tail -1)"
log "UNRES $UNRES"
[ "$UNRES" = "UNRESOLVED_MEASURE 0" ] || { log "V148_FAIL unres ($UNRES)"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/check_yuragi_frontmatter.py >> "$LOG" 2>&1
RC=$?
log "FM_GATE_EXIT $RC"
[ $RC -ne 0 ] && { log "V148_FAIL frontmatter"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/check_leaf_gate.py 18781 >> "$LOG" 2>&1
RC=$?
grep -q "GATE_CLEAN" "$LOG" || { log "V148_FAIL leaf_gate rc=$RC"; rmdir "$LOCK"; exit 1; }
log "LEAF_GATE_CLEAN"

# 6) qbuild（Failed to process 行数 0 ゲート）
QOUT="$W/data/chain_v148_qbuild.out"
cd "$S" || { log "SITE_CD_FAIL"; rmdir "$LOCK"; exit 1; }
rm -f .git/index.lock
"$NODE" quartz/bootstrap-cli.mjs build --output qi-build > "$QOUT" 2>&1
QB=$?
NFP=$(grep -c "Failed to process" "$QOUT" || true)
log "QBUILD_EXIT $QB failed_to_process=$NFP"
[ $QB -ne 0 ] && { log "V148_FAIL qbuild rc=$QB"; rmdir "$LOCK"; exit 1; }
[ "$NFP" != "0" ] && { log "V148_FAIL qbuild_content failed=$NFP"; rmdir "$LOCK"; exit 1; }

# 7) site commit/push（publish 完走後）
git add -A
git "${GITID[@]}" commit -q -m "subjects: noq クリーン再建 + 決定論定義全面収束 supplement（chain v148）"
SC=$?
[ $SC -ne 0 ] && git "${GITID[@]}" commit -q -m "subjects: chain v148 publish"
SC=$?
log "SITE_COMMIT_EXIT $SC"
[ $SC -ne 0 ] && { log "V148_FAIL site_commit"; rmdir "$LOCK"; exit 1; }
git push -q origin main
SP=$?
log "SITE_PUSH_EXIT $SP"
[ $SP -ne 0 ] && { log "V148_FAIL site_push"; rmdir "$LOCK"; exit 1; }
SHA="$(git rev-parse HEAD)"

# 8) work commit/push
cd "$W"
rm -f .git/index.lock
git add -A
git "${GITID[@]}" commit -q -m "subjects: chain v148 noq 再建・det defs・全面 supplement・恒久スクリプト（supplement_full/html_balance/ci_watch）"
WC=$?
[ $WC -ne 0 ] && git "${GITID[@]}" commit -q -m "subjects: chain v148 ledger"
WC=$?
log "WORK_COMMIT_EXIT $WC"
git push -q origin main
log "WORK_PUSH_EXIT $?"

# 9) CI watch（success まで・失敗は ABORT 印字）
"$PY" -u scripts/ci_watch.py allusionistwiki/YuragiWiki "$SHA" 60 120 >> "$LOG" 2>&1
CW=$?
log "CIWATCH_EXIT $CW sha=$SHA"
[ $CW -ne 0 ] && { log "V148_FAIL ciwatch"; rmdir "$LOCK"; exit 1; }
log "=== V148 DONE site=$SHA ==="
rmdir "$LOCK"
exit 0
