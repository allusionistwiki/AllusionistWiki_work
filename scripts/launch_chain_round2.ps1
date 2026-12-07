$p = Start-Process -FilePath 'powershell' -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','C:\Users\d5dx\Downloads\Code\AllusionistWiki_work\scripts\chain_system_llm_round2.ps1' -PassThru
Write-Output ("PID=" + $p.ProcessId)
