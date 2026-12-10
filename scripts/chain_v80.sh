#!/usr/bin/env bash
# chain_v80: (leaf clusters applied, GATE_CLEAN) -> publish -> linkfix x2 -> frontmatter gate -> local qbuild -> site commit/push -> work commit/push
# merge 段なし: system_map は apply_leaf_clusters 適用済みで、merge 再走は連番 rename を再生成で消す。
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
OUT="$TMPDIR/chain_v80.out"
log(){ echo "$1 $(date +%H:%M:%S)" >> "$OUT"; }
log "START"
cd "$W" || { log "WORK_CD_FAIL"; exit 1; }

PY="$(echo /c/Users/d5dx/AppData/Local/hermes/tools/python-3.14.7*/python)"; "$PY" scripts/publish_yuragi_site.py >> "$OUT" 2>&1
RC=$?
log "PUBLISH_EXIT $RC"
[ $RC -ne 0 ] && { log "CHAIN_ABORT publish"; exit 1; }

PY="$(echo /c/Users/d5dx/AppData/Local/hermes/tools/python-3.14.7*/python)"; "$PY" scripts/linkfix_yuragi.py >> "$OUT" 2>&1
log "LINKFIX1_EXIT $?"
PY="$(echo /c/Users/d5dx/AppData/Local/hermes/tools/python-3.14.7*/python)"; "$PY" scripts/linkfix_yuragi.py >> "$OUT" 2>&1
log "LINKFIX2_EXIT $?"

PY="$(echo /c/Users/d5dx/AppData/Local/hermes/tools/python-3.14.7*/python)"; "$PY" scripts/check_yuragi_frontmatter.py >> "$OUT" 2>&1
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
git commit -q -m "L1: v80 — 同系N連番排除 主体系クラスタ適用（apply_leaf_clusters 4172葉 2..20 GATE_CLEAN）"
log "SITE_COMMIT_EXIT $?"
git push -q origin main
log "SITE_PUSH_EXIT $?"

cd "$W"
git add -A
git commit -q -m "L1: v80 — 同系N連番排除 主体系クラスタ適用（apply_leaf_clusters: absorb2/split8/manual19、leaf_clusters 台帳 95/95、gate_ledger 更新）"
log "WORK_COMMIT_EXIT $?"
git push -q origin main
log "WORK_PUSH_EXIT $?"
log "V80_DONE"
