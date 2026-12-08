#!/usr/bin/env bash
# chain_v68: merge (R1+v5 verdicts 68) -> publish -> linkfix x2 -> frontmatter gate -> local qbuild -> site commit/push -> work commit/push
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
OUT="$TMPDIR/chain_v68.out"
log(){ echo "$1 $(date +%H:%M:%S)" >> "$OUT"; }
log "START"
cd "$W" || { log "WORK_CD_FAIL"; exit 1; }

python scripts/classify_yuragi_system_merge.py >> "$OUT" 2>&1
MG=$?
log "MERGE_EXIT $MG"
[ $MG -ne 0 ] && { log "CHAIN_ABORT merge"; exit 1; }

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
"$NODE" quartz/bootstrap-cli.mjs build >> "$OUT" 2>&1
QB=$?
log "QBUILD_EXIT $QB"
[ $QB -ne 0 ] && { log "CHAIN_ABORT qbuild"; exit 1; }

git add -A
git commit -q -m "L1: v68 — system 軸 v5 監査500件全件実読 裁定68件登録（type直写像・world篇準則）+ 規則R1 メタ創作活動=メタコミュニティ統一"
log "SITE_COMMIT_EXIT $?"
git push -q origin main
log "SITE_PUSH_EXIT $?"

cd "$W"
git add -A
git commit -q -m "L1: system v68 — merge R1+裁定611 GATE_CLEAN + audit_v5 major 66/500 原因分類 + gate_ledger audit_v5 更新"
log "WORK_COMMIT_EXIT $?"
git push -q origin main
log "WORK_PUSH_EXIT $?"
log "V68_DONE"
