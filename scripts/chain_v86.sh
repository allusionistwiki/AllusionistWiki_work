#!/usr/bin/env bash
# chain_v86: (GEN 45 rename 雑多3->1・SEQ0 GATE_CLEAN 2971葉) -> publish -> linkfix x2 -> frontmatter gate -> local qbuild -> site commit/push -> work commit/push
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
OUT="$TMPDIR/chain_v86.out"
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
git "${GITID[@]}" commit -q -m "L1: v86 — 雑多・バケット葉 主体系名化（GEN 45・雑多 3->1・SEQ0 GATE_CLEAN 2971葉 2..20）"
SC=$?
log "SITE_COMMIT_EXIT $SC"
[ $SC -ne 0 ] && git "${GITID[@]}" commit -q -m "L1: v86 — 雑多・バケット葉 主体系名化（GEN 45・雑多 3->1・SEQ0 GATE_CLEAN 2971葉 2..20）" && SC=0
log "SITE_COMMIT_RETRY_EXIT $SC"
[ $SC -ne 0 ] && { log "CHAIN_ABORT site_commit"; exit 1; }
git push -q origin main
log "SITE_PUSH_EXIT $?"

cd "$W"
git add -A
git "${GITID[@]}" commit -q -m "L1: v86 — GEN 45 rename 台帳 + gen_seq_rename EXTRA 配線修復 + gate_ledger v86 更新"
WC=$?
log "WORK_COMMIT_EXIT $WC"
[ $WC -ne 0 ] && git "${GITID[@]}" commit -q -m "L1: v86 — GEN 45 rename 台帳 + gen_seq_rename EXTRA 配線修復 + gate_ledger v86 更新" && WC=0
log "WORK_COMMIT_RETRY_EXIT $WC"
[ $WC -ne 0 ] && { log "CHAIN_ABORT work_commit"; exit 1; }
git push -q origin main
log "WORK_PUSH_EXIT $?"
log "V86_DONE"
