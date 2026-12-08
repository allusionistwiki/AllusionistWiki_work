# wait for running publish (PID arg) -> linkfix x2 -> site commit -> push
$ErrorActionPreference = "Continue"
$log = "C:\Users\d5dx\Downloads\Code\AllusionistWiki_work\data\log_v65_finalize.log"
Add-Content $log "=== V65-FINALIZE launched $(Get-Date)"
while (Get-Process -Id 14744 -ErrorAction SilentlyContinue) { Start-Sleep -Seconds 20 }
Add-Content $log "=== publish pid gone $(Get-Date)"
Set-Location "C:\Users\d5dx\Downloads\Code\AllusionistWiki_work"
python scripts\linkfix_yuragi.py *>> $log
Add-Content $log "=== linkfix1 rc=$LASTEXITCODE $(Get-Date)"
python scripts\linkfix_yuragi.py *>> $log
Add-Content $log "=== linkfix2 rc=$LASTEXITCODE $(Get-Date)"
Set-Location "C:\Users\d5dx\Downloads\Code\YuragiWiki"
Remove-Item ".git\index.lock" -ErrorAction SilentlyContinue
Start-Sleep -Seconds 5
git add -A
git commit -q -F "C:\Users\d5dx\AppData\Local\Temp\site_v65_msg.txt"
Add-Content $log "=== commit rc=$LASTEXITCODE $(Get-Date)"
git push -q origin main
Add-Content $log "=== push rc=$LASTEXITCODE $(Get-Date)"
git log --oneline -1 *>> $log
Add-Content $log "=== V65-FINALIZE DONE $(Get-Date)"
