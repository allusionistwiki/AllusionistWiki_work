#!/usr/bin/env bash
# chain_v88: (final map GATE_CLEAN 3107葉) -> publish -> linkfix x2 -> fm -> qbuild -> site+work commit/push（v87 は publish 併走レースで qbuild ENOENT）
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
OUT="$TMPDIR/chain_v88.out"
GITID=(-c user.name=allusionistwiki -c user.email=allusionist.wiki@gmail.com)
log(){ echo "$1 $(date +%H:%M:%S)" >> "$OUT"; }
log "START"
cd "$W" || { log "WORK_CD_FAIL"; exit 1; }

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
git "${GITID[@]}" commit -q -m "L1: v88 — v6-new 監査 500件全件実読 major182 裁定適用・manual 38 分割・GATE_CLEAN 2..20"
SC=$?
log "SITE_COMMIT_EXIT $SC"
[ $SC -ne 0 ] && git "${GITID[@]}" commit -q -m "L1: v88 — v6-new 監査 500件全件実読 major182 裁定適用・manual 38 分割・GATE_CLEAN 2..20" && SC=0
log "SITE_COMMIT_RETRY_EXIT $SC"
[ $SC -ne 0 ] && { log "CHAIN_ABORT site_commit"; exit 1; }
git push -q origin main
log "SITE_PUSH_EXIT $?"

cd "$W"
git add -A
git "${GITID[@]}" commit -q -m "L1: v88 — v6-new 監査台帳（audit_v6_read 500・v6_verdict_reg 182・manual_split 38・gate_ledger v6-new 更新）"
WC=$?
log "WORK_COMMIT_EXIT $WC"
[ $WC -ne 0 ] && git "${GITID[@]}" commit -q -m "L1: v88 — v6-new 監査台帳（audit_v6_read 500・v6_verdict_reg 182・manual_split 38・gate_ledger v6-new 更新）" && WC=0
log "WORK_COMMIT_RETRY_EXIT $WC"
[ $WC -ne 0 ] && { log "CHAIN_ABORT work_commit"; exit 1; }
git push -q origin main
log "WORK_PUSH_EXIT $?"
log "V86_DONE"
