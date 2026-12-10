#!/usr/bin/env bash
# chain_v80c: (publish/linkfix/FM done) -> qbuild -> site commit/push -> work commit/push
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
OUT="$TMPDIR/chain_v80c.out"
log(){ echo "$1 $(date +%H:%M:%S)" >> "$OUT"; }
log "START"
NODE="$(command -v node)"
cd "$S" || { log "SITE_CD_FAIL"; exit 1; }
"$NODE" quartz/bootstrap-cli.mjs build >> "$OUT" 2>&1
QB=$?
log "QBUILD_EXIT $QB"
[ $QB -ne 0 ] && { log "CHAIN_ABORT qbuild"; exit 1; }

git add -A
git commit -q -m "L1: v80 — 同系N連番排除 主体系クラスタ適用（apply_leaf_clusters 4172葉 2..20 GATE_CLEAN）"
log "SITE_COMMIT_EXIT $?"
git push -q origin main
log "SITE_PUSH_EXIT $?"

cd "$W"
git add -A
git commit -q -m "L1: v80 — 同系N連番排除 主体系クラスタ適用（apply_leaf_clusters: absorb2/split8/manual19、leaf_clusters 台帳 95/95、gate_ledger v80 更新）"
log "WORK_COMMIT_EXIT $?"
git push -q origin main
log "WORK_PUSH_EXIT $?"
log "V80C_DONE"
