#!/usr/bin/env bash
# chain_v150: namesupport DONE 監視 -> 主題面全再生成（改名反映）-> det defs -> supplement -> publish
#   -> cn sweep -> html 均衡 -> linkfix x2 -> unres0 -> FM -> leaf gate -> qbuild -> site push -> work push -> CI watch
# 恒久教訓準拠: PY echo-glob、lock 残留除去、publish 完走後に git add、全ゲート ABORT 式、chain 単一起動。
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
NSOUT="C:/Users/d5dx/AppData/Local/hermes/profiles/awiki2/cache/scratch/namesupport_lane.out"
LOG="$W/data/chain_v150.log"
LOCK="$W/data/v150.lock"
PY="$(echo /c/Users/d5dx/AppData/Local/hermes/tools/python-*/python.exe)"
GITID=(-c user.name=allusionistwiki -c user.email=allusionist.wiki@gmail.com)
log(){ echo "$1 $(date +%H:%M:%S)" >> "$LOG"; }

if ! mkdir "$LOCK" 2>/dev/null; then echo "LOCKED $(date +%H:%M:%S)" >> "$LOG"; exit 0; fi
[ -x "$PY" ] || { log "PY_EXIT127"; rmdir "$LOCK"; exit 1; }
NODE="$(command -v node)"
log "V150_START py=$PY node=$NODE"
cd "$W" || { log "WORK_CD_FAIL"; rmdir "$LOCK"; exit 1; }

# 0) namesupport DONE マーカー待ち（最大 6 時間・120s 刻み）
i=0
while [ $i -lt 180 ]; do
  if grep -q "NAMESUPPORT DONE" "$NSOUT" 2>/dev/null; then break; fi
  sleep 120; i=$((i+1))
done
grep -q "NAMESUPPORT DONE" "$NSOUT" 2>/dev/null || { log "V150_TIMEOUT namesupport"; rmdir "$LOCK"; exit 1; }
log "NS_DONE_WATCHED"

# 1) subject pages 全再生成（short_names last-wins 改名反映）
"$PY" -u scripts/build_newwiki_subject_pages.py >> "$LOG" 2>&1
RC=$?
grep -q "SUBJECT_PAGES_DONE" "$LOG" || { log "V150_FAIL rebuild rc=$RC"; rmdir "$LOCK"; exit 1; }
log "REBUILD_EXIT $RC"

# 2) 決定論定義組立 + latest.txt 差替
DETRID="$(date +%Y%m%dT%H%M)_l1det2"
YJ_DET_RUN="$DETRID" "$PY" -u scripts/build_subject_defs_deterministic.py >> "$LOG" 2>&1
RC=$?
grep -q "DET_DONE" "$LOG" || { log "V150_FAIL det rc=$RC"; rmdir "$LOCK"; exit 1; }
echo -n "$DETRID" > "$W/work/yuragi/newwiki/subject_pages/latest.txt"
log "DET_DONE run=$DETRID"

# 3) 全面 supplement
"$PY" -u scripts/build_subject_defs_supplement_full.py >> "$LOG" 2>&1
RC=$?
grep -q "SUPPF_WRITTEN" "$LOG" || { log "V150_FAIL suppf rc=$RC"; rmdir "$LOCK"; exit 1; }
log "SUPPF_EXIT $RC"

# 4) publish 連鎖
"$PY" -u scripts/publish_yuragi_site.py >> "$LOG" 2>&1
RC=$?
log "PUBLISH_EXIT $RC"
[ $RC -ne 0 ] && { log "V150_FAIL publish"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/publish_newwiki_subjects.py >> "$LOG" 2>&1
log "SUBJ_PUBLISH_EXIT $?"

# 5) 恒久ゲート
"$PY" -u scripts/cn_sweep_yuragi.py >> "$LOG" 2>&1
RC=$?
log "CN_SWEEP_EXIT $RC"
[ $RC -ne 0 ] && { log "V150_FAIL cn_sweep"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/scan_html_balance.py >> "$LOG" 2>&1
RC=$?
log "HTML_BAL_EXIT $RC"
[ $RC -ne 0 ] && { log "V150_FAIL html_balance"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/linkfix_yuragi.py >> "$LOG" 2>&1
log "LINKFIX1_EXIT $?"
"$PY" -u scripts/linkfix_yuragi.py >> "$LOG" 2>&1
log "LINKFIX2_EXIT $?"
UNRES="$("$PY" -u scripts/scan_yuragi_unresolved.py 2>> "$LOG" | grep -o "unresolved=[0-9]*" | tail -1)"
log "UNRES $UNRES"
[ "$UNRES" = "unresolved=0" ] || { log "V150_FAIL unres ($UNRES)"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/check_yuragi_frontmatter.py >> "$LOG" 2>&1
RC=$?
log "FM_GATE_EXIT $RC"
[ $RC -ne 0 ] && { log "V150_FAIL frontmatter"; rmdir "$LOCK"; exit 1; }
"$PY" -u scripts/check_leaf_gate.py 18781 >> "$LOG" 2>&1
RC=$?
grep -q "GATE_CLEAN" "$LOG" || { log "V150_FAIL leaf_gate rc=$RC"; rmdir "$LOCK"; exit 1; }
log "LEAF_GATE_CLEAN"

# 6) qbuild（Failed to process 0 ゲート）
QOUT="$W/data/chain_v150_qbuild.out"
cd "$S" || { log "SITE_CD_FAIL"; rmdir "$LOCK"; exit 1; }
rm -f .git/index.lock
"$NODE" quartz/bootstrap-cli.mjs build --output qi-build > "$QOUT" 2>&1
RC=$?
NFP=$(grep -c "Failed to process" "$QOUT" 2>/dev/null)
[ -z "$NFP" ] && NFP=0
log "QBUILD_EXIT $RC failed_to_process=$NFP"
[ $RC -ne 0 ] && { log "V150_FAIL qbuild"; rmdir "$LOCK"; exit 1; }
[ "$NFP" != "0" ] && { log "V150_FAIL qbuild_failedlines=$NFP"; rmdir "$LOCK"; exit 1; }

# 7) site commit/push
cd "$S" || { log "SITE_CD_FAIL"; rmdir "$LOCK"; exit 1; }
rm -f .git/index.lock
git add -A content 2>/dev/null
git add -A 2>/dev/null
git "${GITID[@]}" commit -q -m "subjects: namesupport 改名反映 + v32 majors 適用（chain v150）" 2>&1 | tail -2 >> "$LOG"
SC=$?
SHA="$(git rev-parse HEAD)"
git push -q origin main
SP=$?
log "SITE_COMMIT_EXIT $SC push=$SP sha=$SHA"
[ $SP -ne 0 ] && { log "V150_FAIL site_push"; rmdir "$LOCK"; exit 1; }

# 8) work commit/push
cd "$W" || { log "WORK_CD_FAIL2"; rmdir "$LOCK"; exit 1; }
rm -f .git/index.lock
git add -A 2>/dev/null
git "${GITID[@]}" commit -q -m "chain v150: namesupport 完走反映 + v32 majors apply（site=$SHA）" 2>&1 | tail -2 >> "$LOG"
git push -q origin/main 2>/dev/null; git push -q origin main
log "WORK_PUSH_EXIT $?"

# 9) CI watch
"$PY" -u scripts/ci_watch.py allusionistwiki/YuragiWiki "$SHA" 60 120 >> "$LOG" 2>&1
CW=$?
[ $CW -ne 0 ] && { log "V150_FAIL ciwatch"; rmdir "$LOCK"; exit 1; }
log "=== V150 DONE site=$SHA ==="
rmdir "$LOCK"
