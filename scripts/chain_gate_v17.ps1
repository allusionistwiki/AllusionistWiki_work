Set-Location 'C:\Users\d5dx\Downloads\Code\AllusionistWiki_work'
$log = 'C:\Users\d5dx\Downloads\Code\AllusionistWiki_work\data\log_gate_v17.ps.log'
Add-Content $log "=== GATE-V17 chain launched $(Get-Date)"
$pid_pub = 27396
$deadline = (Get-Date).AddMinutes(100)
while ((Get-Date) -lt $deadline) {
  $p = Get-Process -Id $pid_pub -ErrorAction SilentlyContinue
  if (-not $p) { break }
  Start-Sleep -Seconds 120
}
$pub = Get-Process -Id $pid_pub -ErrorAction SilentlyContinue
if ($pub) {
  Add-Content $log "=== PUB-27396 STILL RUNNING AT DEADLINE, SKIP SHEET $(Get-Date)"
  exit 1
}
Add-Content $log "=== publish pid gone, generating v17 sheet $(Get-Date)"
$env:YJ_AUDIT_SEED = "20261225"
$env:YJ_AUDIT_VER = "v17"
python scripts\build_system_audit_sheet.py *>> $log
Add-Content $log "=== sheet rc=$LASTEXITCODE $(Get-Date)"
Add-Content $log "=== GATE-V17 SHEET DONE $(Get-Date)"
