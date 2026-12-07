Set-Location 'C:\Users\d5dx\Downloads\Code\AllusionistWiki_work'
$log = 'C:\Users\d5dx\Downloads\Code\AllusionistWiki_work\data\log_system_pub.ps.log'
Add-Content $log "=== PUB-CHAIN launched $(Get-Date)"
python scripts\publish_yuragi_site.py *>> $log
Add-Content $log "=== publish rc=$LASTEXITCODE $(Get-Date)"
python scripts\linkfix_yuragi.py *>> $log
Add-Content $log "=== linkfix1 rc=$LASTEXITCODE $(Get-Date)"
python scripts\linkfix_yuragi.py *>> $log
Add-Content $log "=== linkfix2 rc=$LASTEXITCODE $(Get-Date)"
Add-Content $log "=== PUB-CHAIN DONE $(Get-Date)"
