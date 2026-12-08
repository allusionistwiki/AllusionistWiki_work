#!/usr/bin/env bash
# chain_v67b: v67b resume = publish -> linkfix x2 -> frontmatter gate -> local qbuild -> site commit/push -> work commit/push
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
OUT="$TMPDIR/chain_v67b.out"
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
"$NODE" quartz/bootstrap-cli.mjs build >> "$OUT" 2>&1
QB=$?
log "QBUILD_EXIT $QB"
[ $QB -ne 0 ] && { log "CHAIN_ABORT qbuild"; exit 1; }

git add -A
git commit -q -m "L1: v67b — system 軸 v67 規則+v4 監査500件実読裁定35件（major 37 原因分類: 実況/実創作系 world 統一・主体ドメイン是正・AE 作中語/自己開示除外）"
log "SITE_COMMIT_EXIT $?"
git push -q origin main
PS=$?
log "SITE_PUSH_EXIT $PS"

cd "$W"
git add -A
git commit -q -m "L1: v67b chain — merge 486裁定 GATE_CLEAN + v4 audit notes (major 37/500) + gate_ledger v67b"
log "WORK_COMMIT_EXIT $?"
git push -q origin main
log "WORK_PUSH_EXIT $?"
log "V67B_DONE"
