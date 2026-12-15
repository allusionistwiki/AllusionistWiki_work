#!/usr/bin/env bash
# chain_v118: v117 完走監視 -> v30 裁定集計適用 -> 2nd publish(v30是正+subject再生成) -> linkfix x2 -> fm -> qbuild -> commit/push
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
T="C:/Users/d5dx/AppData/Local/Temp"
OUT="$T/chain_v118.out"
PY="$(echo /c/Users/d5dx/AppData/Local/hermes/tools/python-*/python.exe)"
GITID=(-c user.name=allusionistwiki -c user.email=allusionist.wiki@gmail.com)
log(){ echo "$1 $(date +%H:%M:%S)" >> "$OUT"; }
log "START"

for i in $(seq 1 180); do
  A=0; B=0; C=0
  grep -q "V117_DONE" "$T/chain_v117.out" 2>/dev/null && A=1
  grep -q "SUBJECT_PAGES_DONE" "$T/subj_regen2.log" 2>/dev/null && B=1
  grep -q "V30_JF2 DONE" "$T/v30_jf2.log" 2>/dev/null && C=1
  [ "$A" = 1 ] && [ "$B" = 1 ] && [ "$C" = 1 ] && break
  sleep 120
done
if [ "$i" = 180 ]; then log "CHAIN_TIMEOUT wait v117=$A subj=$B jf2=$C"; exit 1; fi
log "WAIT_DONE"

cd "$W" || { log "WORK_CD_FAIL"; exit 1; }
"$PY" -u scripts/aggregate_v27_verdicts.py --ver v30 >> "$OUT" 2>&1
log "AGG_EXIT $?"
"$PY" -u scripts/apply_v30_majors.py >> "$OUT" 2>&1
AP=$?
log "APPLY_EXIT $AP"
[ $AP -ne 0 ] && { log "CHAIN_ABORT apply_v30"; exit 1; }

"$PY" -u scripts/check_leaf_gate.py 18781 >> "$OUT" 2>&1
log "GATE_EXIT $?"
grep -q "GATE_CLEAN" "$OUT" || { log "CHAIN_ABORT gate"; exit 1; }
"$PY" scripts/scan_bad_leaf_names.py >> "$OUT" 2>&1
log "BADSCAN_EXIT $?"

"$PY" -u scripts/publish_yuragi_site.py >> "$OUT" 2>&1
RC=$?
log "PUBLISH_EXIT $RC"
[ $RC -ne 0 ] && { log "CHAIN_ABORT publish"; exit 1; }
"$PY" -u scripts/publish_newwiki_subjects.py >> "$OUT" 2>&1
log "SUBJ_PUBLISH_EXIT $?"

"$PY" -u scripts/linkfix_yuragi.py >> "$OUT" 2>&1
log "LINKFIX1_EXIT $?"
"$PY" -u scripts/linkfix_yuragi.py >> "$OUT" 2>&1
log "LINKFIX2_EXIT $?"

"$PY" scripts/check_yuragi_frontmatter.py >> "$OUT" 2>&1
FM=$?
log "FM_GATE_EXIT $FM"
[ $FM -ne 0 ] && { log "CHAIN_ABORT frontmatter"; exit 1; }

NODE="$(command -v node)"
cd "$S" || { log "SITE_CD_FAIL"; exit 1; }
rm -f .git/index.lock
rm -rf public/widx_units 2>/dev/null
"$NODE" quartz/bootstrap-cli.mjs build --output qi-build >> "$OUT" 2>&1
QB=$?
log "QBUILD_EXIT $QB"
[ $QB -ne 0 ] && { log "CHAIN_ABORT qbuild"; exit 1; }

git add -A
git "${GITID[@]}" commit -q -m "system: v30 audit major 是正 2次 publish（meta world 是正・葉移設・subject 再生成供給・GATE_CLEAN）"
SC=$?
log "SITE_COMMIT_EXIT $SC"
[ $SC -ne 0 ] && git "${GITID[@]}" commit -q -m "system: v30 major fixes 2nd publish" && SC=0
[ $SC -ne 0 ] && { log "CHAIN_ABORT site_commit"; exit 1; }
git push -q origin main
log "SITE_PUSH_EXIT $?"

cd "$W"
rm -f .git/index.lock
git add -A
git "${GITID[@]}" commit -q -m "system: v30 裁定集計・apply_v30_majors 恒久レーン・l0_quotes 和集合 20573/3831・subject 再生成台帳"
WC=$?
log "WORK_COMMIT_EXIT $WC"
[ $WC -ne 0 ] && git "${GITID[@]}" commit -q -m "system: v30 ledger" && WC=0
[ $WC -ne 0 ] && { log "CHAIN_ABORT work_commit"; exit 1; }
git push -q origin main
log "WORK_PUSH_EXIT $?"
log "=== V118 DONE ==="
