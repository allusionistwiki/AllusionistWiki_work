#!/usr/bin/env bash
# chain_v89: 葉名称回収レーン（GEN+設定系 緩和リネーム）-> leaf gate -> publish -> linkfix x2 -> fm -> qbuild -> site+work commit/push
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
OUT="C:/Users/d5dx/AppData/Local/Temp/chain_v89.out"
PY="C:/Users/d5dx/AppData/Local/hermes/tools/python-3.14.7+20260901-win32-x64/python.exe"
GITID=(-c user.name=allusionistwiki -c user.email=allusionist.wiki@gmail.com)
log(){ echo "$1 $(date +%H:%M:%S)" >> "$OUT"; }
log "START"
cd "$W" || { log "WORK_CD_FAIL"; exit 1; }

export YJ_SEQ_RELAX=1
export YJ_SEQ_EXTRA='世界観設定|世界設定|神話設定|異界設定|創世設定|人物設定|キャラクター設定|必殺技設定|設定資料|設定文|設定集|設定解説|総覧|資料|記述|解説$|雑談'

"$PY" -u scripts/gen_seq_rename.py >> "$OUT" 2>&1
GEN=$?
log "GEN_EXIT $GEN"
[ $GEN -ne 0 ] && { log "CHAIN_ABORT gen"; exit 1; }

"$PY" -u scripts/check_leaf_gate.py 18781 >> "$OUT" 2>&1
GATE=$?
log "GATE_EXIT $GATE"
[ $GATE -ne 0 ] && { log "CHAIN_ABORT gate"; exit 1; }

# publish 併走ゲート: content 面を読む python（embed_rag 等）稼働中は待機
for i in 1 2 3 4 5 6; do
  N=$(powershell -NoProfile -Command "(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\").CommandLine -match 'embed_rag' | Where-Object {$_} | Measure-Object | Select-Object -ExpandProperty Count" 2>/dev/null | tr -d '\r\n')
  [ "${N:-1}" = "0" ] && break
  log "PUBLISH_WAIT embed_rag_running=$i"
  sleep 120
done

"$PY" scripts/publish_yuragi_site.py >> "$OUT" 2>&1
RC=$?
log "PUBLISH_EXIT $RC"
[ $RC -ne 0 ] && { log "CHAIN_ABORT publish"; exit 1; }

"$PY" scripts/linkfix_yuragi.py >> "$OUT" 2>&1
log "LINKFIX1_EXIT $?"
"$PY" scripts/linkfix_yuragi.py >> "$OUT" 2>&1
log "LINKFIX2_EXIT $?"

"$PY" scripts/check_yuragi_frontmatter.py >> "$OUT" 2>&1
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
git "${GITID[@]}" commit -q -m "L1: v89 — 葉名称回収レーン 41+設定系 緩和リネーム・既存主体系吸収・GATE_CLEAN 2..20"
SC=$?
log "SITE_COMMIT_EXIT $SC"
[ $SC -ne 0 ] && git "${GITID[@]}" commit -q -m "L1: v89 — 葉名称回収レーン 41+設定系 緩和リネーム・既存主体系吸収・GATE_CLEAN 2..20" && SC=0
log "SITE_COMMIT_RETRY_EXIT $SC"
[ $SC -ne 0 ] && { log "CHAIN_ABORT site_commit"; exit 1; }
git push -q origin main
log "SITE_PUSH_EXIT $?"

cd "$W"
git add -A
git "${GITID[@]}" commit -q -m "L1: v89 — 葉名称回収レーン台帳（seq_rename 緩和モード YJ_SEQ_RELAX・check_leaf_gate 追加）"
WC=$?
log "WORK_COMMIT_EXIT $WC"
[ $WC -ne 0 ] && git "${GITID[@]}" commit -q -m "L1: v89 — 葉名称回収レーン台帳（seq_rename 緩和モード YJ_SEQ_RELAX・check_leaf_gate 追加）" && WC=0
log "WORK_COMMIT_RETRY_EXIT $WC"
[ $WC -ne 0 ] && { log "CHAIN_ABORT work_commit"; exit 1; }
git push -q origin main
log "WORK_PUSH_EXIT $?"
log "V89_DONE"
