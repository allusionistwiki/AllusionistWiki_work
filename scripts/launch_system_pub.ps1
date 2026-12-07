$p = Start-Process -FilePath 'powershell' -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','C:\Users\d5dx\Downloads\Code\AllusionistWiki_work\scripts\chain_system_pub.ps1' -PassThru
Write-Output ("PID=" + $p.ProcessId)
