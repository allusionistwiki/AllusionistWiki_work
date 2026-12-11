#!/usr/bin/env bash
# chain_v26: v26 監査収束（75 裁定適用済 map）-> leaf gate 検証 -> publish -> linkfix x2 -> fm -> qbuild -> site+work commit/push -> embed RAG 増分
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
OUT="C:/Users/d5dx/AppData/Local/Temp/chain_v26.out"
PY="$(echo /c/Users/d5dx/AppData/Local/hermes/tools/python-*/python)"
GITID=(-c user.name=allusionistwiki -c user.email=allusionist.wiki@gmail.com)
log(){ echo "$1 $(date +%H:%M:%S)" >> "$OUT"; }
log "START"
cd "$W" || { log "WORK_CD_FAIL"; exit 1; }

"$PY" -u scripts/check_leaf_gate.py 18781 >> "$OUT" 2>&1
GATE=$?
log "GATE_EXIT $GATE"
[ $GATE -ne 0 ] && { log "CHAIN_ABORT gate"; exit 1; }

# publish 併走ゲート: content 面を読む python（embed_rag 等）稼働中は待機
for i in 1 2 3 4 5 6; do
  N=$(powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ForEach-Object { \$_.CommandLine } | Select-String -Pattern 'embed_rag' | Measure-Object | Select-Object -ExpandProperty Count" 2>/dev/null | tr -d '\r\n')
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

"$PY" -u scripts/check_yuragi_frontmatter.py >> "$OUT" 2>&1
FM=$?
log "FM_GATE_EXIT $FM"
[ $FM -ne 0 ] && { log "CHAIN_ABORT frontmatter"; exit 1; }

NODE="$(command -v node)"
cd "$S" || { log "SITE_CD_FAIL"; exit 1; }
rm -f .git/index.lock
"$NODE" quartz/bootstrap-cli.mjs build >> "$OUT" 2>&1
QB=$?
log "QBUILD_EXIT $QB"
[ $QB -ne 0 ] && { log "CHAIN_ABORT qbuild"; exit 1; }

git add -A
git "${GITID[@]}" commit -q -m "L1: v90 — v26 監査 75 裁定適用（world/type/meta・葉名維持）・規則L 23件・GATE_CLEAN 2..20 seq0"
SC=$?
log "SITE_COMMIT_EXIT $SC"
[ $SC -ne 0 ] && git "${GITID[@]}" commit -q -m "L1: v90 — v26 監査 75 裁定適用・規則L 23件・GATE_CLEAN 2..20 seq0" && SC=0
log "SITE_COMMIT_RETRY_EXIT $SC"
[ $SC -ne 0 ] && { log "CHAIN_ABORT site_commit"; exit 1; }
git push -q origin main
log "SITE_PUSH_EXIT $?"

cd "$W"
git add -A
git "${GITID[@]}" commit -q -m "L1: v26 監査台帳（500件完読・live 75 裁定登録 v26live・規則L 恒久化・gate_ledger v26 記録）"
WC=$?
log "WORK_COMMIT_EXIT $WC"
[ $WC -ne 0 ] && git "${GITID[@]}" commit -q -m "L1: v26 監査台帳（live 75 裁定登録 v26live・規則L 恒久化）" && WC=0
log "WORK_COMMIT_RETRY_EXIT $WC"
[ $WC -ne 0 ] && { log "CHAIN_ABORT work_commit"; exit 1; }
git push -q origin main
log "WORK_PUSH_EXIT $?"

# RAG 増分（content-hash 差分のみ・CPU レーン）
"$PY" -u scripts/embed_rag_corpus.py >> "$OUT" 2>&1
EM=$?
log "EMBED_EXIT $EM"
log "V26_DONE"
