Set-Location 'C:\Users\Users\d5dx\Downloads\Code\AllusionistWiki_work'
$log = 'C:\Users\d5dx\Downloads\Code\AllusionistWiki_work\data\log_v15_after.ps.log'
$publog = 'C:\Users\d5dx\Downloads\Code\AllusionistWiki_work\data\log_system_pub.ps.log'
Add-Content $log "=== V15-AFTER launched $(Get-Date)"
$base = (Select-String -Path $publog -Pattern 'PUB-CHAIN DONE' -SimpleMatch).Count
Add-Content $log "baseline DONE count = $base"
while ($true) {
  Start-Sleep -Seconds 120
  $now = (Select-String -Path $publog -Pattern 'PUB-CHAIN DONE' -SimpleMatch).Count
  if ($now -gt $base) { break }
}
Add-Content $log "=== prior chain DONE seen, start merge $(Get-Date)"
python scripts\classify_yuragi_system_merge.py *>> $log
Add-Content $log "=== merge rc=$LASTEXITCODE $(Get-Date)"
$gate = Select-String -Path $log -Pattern 'GATE_CLEAN' -SimpleMatch
if (-not $gate) {
  Add-Content $log "=== ABORT: leaf gate not CLEAN $(Get-Date)"
  exit 1
}
Add-Content $log "=== GATE_CLEAN ok, run pub chain $(Get-Date)"
& 'C:\Users\d5dx\Downloads\Code\AllusionistWiki_work\scripts\chain_system_pub.ps1'
Add-Content $log "=== pub chain rc=$LASTEXITCODE $(Get-Date)"
python scripts\check_nested_links_gate.py *>> $log
Add-Content $log "=== nested gate rc=$LASTEXITCODE $(Get-Date)"
if ($LASTEXITCODE -ne 0) {
  Add-Content $log "=== ABORT: nested-link gate nonzero $(Get-Date)"
  exit 1
}
git add -A
git -c user.name=allusionistwiki -c user.email=allusionist.wiki@gmail.com commit -q -m "L1: v15 verdicts merge (72) + system axis v15 surface"
git push -q origin main
Add-Content $log "=== work push rc=$LASTEXITCODE $(Get-Date)"
Set-Location 'C:\Users\d5dx\Downloads\Code\YuragiWiki'
git add -A
git -c user.name=allusionistwiki -c user.email=allusionist.wiki@gmail.com commit -q -m "L1: v15 publish (verdicts 72 applied, leaf gate CLEAN, nested gate 0)"
git push -q origin main
git fetch -q
Add-Content $log "=== site push rc=$LASTEXITCODE sha=$(git rev-parse --short HEAD) $(Get-Date)"
Set-Location 'C:\Users\d5dx\Downloads\Code\AllusionistWiki_work'
$env:YJ_AUDIT_SEED = '20261224'
$env:YJ_AUDIT_VER = 'v16'
python scripts\build_system_audit_sheet.py *>> $log
Add-Content $log "=== v16 sheets rc=$LASTEXITCODE $(Get-Date)"
Add-Content $log "=== V15-AFTER DONE $(Get-Date)"
