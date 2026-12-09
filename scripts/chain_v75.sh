#!/usr/bin/env bash
# chain_v75: (v21 verdicts 156 applied + normalize 158 + fold_single 3 GATE_CLEAN 4216 leaves) -> publish -> linkfix x2 -> frontmatter gate -> local qbuild -> site commit/push -> work commit/push
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
OUT="${TMPDIR:-/tmp}/chain_v75.out"
GITID=(-c user.name=allusionistwiki -c user.email=allusionist.wiki@gmail.com)
log(){ echo "$1 $(date +%H:%M:%S)" >> "$OUT"; }
log "START"
cd "$W" || { log "WORK_CD_FAIL"; exit 1; }

rm -f .git/index.lock
python scripts/publish_yuragi_site.py >> "$OUT" 2>&1
RC=$?
log "PUBLISH_EXIT $RC"
[ $RC -ne 0 ] && { log "CHAIN_ABORT publish"; exit 1; }

python scripts/linkfix_yuragi.py >> "$OUT" 2>&1
log "LINKFIX1_EXIT $?"
python scripts/linkfix_yuragi.py >> "$OUT" 2>&1
log "LINKFIX2_EXIT $?"

python scripts/check_yuragi_frontmatter.py >> "$OUT" 2>&1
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
git "${GITID[@]}" commit -q -m "L1: v75 — v21 監査 500件全件実読 裁定156適用（leafsubject 77/world 57/type 19/meta 7/subject 2）・apply+normalize+fold・GATE_CLEAN 4216葉 2..20"
SC=$?
log "SITE_COMMIT_EXIT $SC"
[ $SC -ne 0 ] && git "${GITID[@]}" commit -q -m "L1: v75 — v21 監査 裁定156適用・GATE_CLEAN 4216葉 2..20" && SC=0
log "SITE_COMMIT_RETRY_EXIT $SC"
[ $SC -ne 0 ] && { log "CHAIN_ABORT site_commit"; exit 1; }
git push -q origin main
log "SITE_PUSH_EXIT $?"

cd "$W"
rm -f .git/index.lock
git add -A
git "${GITID[@]}" commit -q -m "L1: v21 監査 500件全件実読(major162/32.4%)・register156/skip6修复・apply+normalize+fold GATE_CLEAN 4216葉・gate_ledger v75 記録"
WC=$?
log "WORK_COMMIT_EXIT $WC"
[ $WC -ne 0 ] && git "${GITID[@]}" commit -q -m "L1: v21 監査 register156適用 GATE_CLEAN 4216葉・gate_ledger v75 記録" && WC=0
log "WORK_COMMIT_RETRY_EXIT $WC"
[ $WC -ne 0 ] && { log "CHAIN_ABORT work_commit"; exit 1; }
git push -q origin main
log "WORK_PUSH_EXIT $?"
log "V75_DONE"
