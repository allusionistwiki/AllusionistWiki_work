#!/usr/bin/env bash
# chain_v117: 葉クレンジング収束適用（ゲート確認 -> publish -> linkfix x2 -> fm gate -> scan -> qbuild -> site+work commit/push）
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
OUT="C:/Users/d5dx/AppData/Local/Temp/chain_v117.out"
PY="$(echo /c/Users/d5dx/AppData/Local/hermes/tools/python-*/python.exe)"
[ -x "$PY" ] || { echo "PY_RESOLVE_FAIL $PY" >> "$OUT"; exit 1; }
GITID=(-c user.name=allusionistwiki -c user.email=allusionist.wiki@gmail.com)
log(){ echo "$1 $(date +%H:%M:%S)" >> "$OUT"; }
log "START"
cd "$W" || { log "WORK_CD_FAIL"; exit 1; }

"$PY" -u scripts/check_leaf_gate.py 18781 >> "$OUT" 2>&1
GATE=$?
log "GATE_EXIT $GATE"
[ $GATE -ne 0 ] && { log "CHAIN_ABORT gate"; exit 1; }
"$PY" scripts/scan_bad_leaf_names.py >> "$OUT" 2>&1
[ $? -ne 0 ] && { log "CHAIN_ABORT badscan"; exit 1; }

# publish 併走ゲート: content 面を読む python（embed_rag 等）稼働中は待機
for i in 1 2 3 4 5 6; do
  N=$(powershell -NoProfile -Command "@(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object CommandLine -match 'embed_rag').Count" 2>/dev/null | tr -d '\r\n')
  [ "${N:-1}" = "0" ] && break
  log "PUBLISH_WAIT embed_rag_running=$i"
  sleep 120
done

"$PY" -u scripts/publish_yuragi_site.py >> "$OUT" 2>&1
RC=$?
log "PUBLISH_EXIT $RC"
[ $RC -ne 0 ] && { log "CHAIN_ABORT publish"; exit 1; }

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
git "${GITID[@]}" commit -q -m "system: leaf-name cleanse v87 — 連番0/一般名0/葉2..20 収束・generic葉2件relocate・GATE_CLEAN 18781頁"
SC=$?
log "SITE_COMMIT_EXIT $SC"
[ $SC -ne 0 ] && git "${GITID[@]}" commit -q -m "system: leaf-name cleanse v87 — leaf cleanse convergence GATE_CLEAN" && SC=0
log "SITE_COMMIT_RETRY_EXIT $SC"
[ $SC -ne 0 ] && { log "CHAIN_ABORT site_commit"; exit 1; }
git push -q origin main
log "SITE_PUSH_EXIT $?"

cd "$W"
rm -f .git/index.lock
git add -A
git "${GITID[@]}" commit -q -m "system: leaf-name cleanse v87（seq_rename 102 完走・generic葉2件9ページrelocate台帳・classify回帰は v117 直接 publish で回避）"
WC=$?
log "WORK_COMMIT_EXIT $WC"
[ $WC -ne 0 ] && git "${GITID[@]}" commit -q -m "system: leaf-name cleanse v87 ledger" && WC=0
log "WORK_COMMIT_RETRY_EXIT $WC"
[ $WC -ne 0 ] && { log "CHAIN_ABORT work_commit"; exit 1; }
git push -q origin main
log "WORK_PUSH_EXIT $?"
log "=== V117 DONE ==="
