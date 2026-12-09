#!/usr/bin/env bash
# chain_v69: (apply_leaf_clusters 済み・GATE_CLEAN 4358 葉) -> publish -> linkfix x2 -> frontmatter gate -> local qbuild -> site commit/push -> work commit/push
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
OUT="$TMPDIR/chain_v69.out"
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
git "${GITID[@]}" commit -q -m "L1: v69 — 同系N連番排除 主体系クラスタ適用"
SC=$?
log "SITE_COMMIT_EXIT $SC"
[ $SC -ne 0 ] && git "${GITID[@]}" commit -q -m "L1: v69 — 同系N連番排除 主体系クラスタ適用" && SC=0
log "SITE_COMMIT_RETRY_EXIT $SC"
[ $SC -ne 0 ] && { log "CHAIN_ABORT site_commit"; exit 1; }
git push -q origin main
log "SITE_PUSH_EXIT $?"

cd "$W"
git add -A
git "${GITID[@]}" commit -q -m "L1: v69 — apply_leaf_clusters GATE_CLEAN 4358 葉 2..20（manual 20 適用）+ gate_ledger 更新"
WC=$?
log "WORK_COMMIT_EXIT $WC"
[ $WC -ne 0 ] && git "${GITID[@]}" commit -q -m "L1: v69 — apply_leaf_clusters GATE_CLEAN 4358 葉 2..20（manual 20 適用）+ gate_ledger 更新" && WC=0
log "WORK_COMMIT_RETRY_EXIT $WC"
[ $WC -ne 0 ] && { log "CHAIN_ABORT work_commit"; exit 1; }
git push -q origin main
log "WORK_PUSH_EXIT $?"
log "V69_DONE"
