Set-Location 'C:\Users\d5dx\Downloads\Code\AllusionistWiki_work'
$log = 'C:\Users\d5dx\Downloads\Code\AllusionistWiki_work\data\system_llm_chain.log'
Add-Content $log "=== chain launched $(Get-Date)"
# wait for running entities process to exit
while (Get-Process -Id 29204 -ErrorAction SilentlyContinue) { Start-Sleep -Seconds 60 }
Add-Content $log "=== entities process exited $(Get-Date)"
foreach ($layer in @('works','allusion','topics')) {
  Add-Content $log "=== start $layer $(Get-Date)"
  python scripts\classify_yuragi_system_llm.py --layer $layer *>> $log
  Add-Content $log "=== end $layer rc=$LASTEXITCODE $(Get-Date)"
}
Add-Content $log "=== SYSTEM-LLM-CHAIN DONE $(Get-Date)"
