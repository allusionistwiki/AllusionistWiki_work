$work = 'C:\Users\5dx'
$work = 'C:\Users\d5dx\Downloads\Code\AllusionistWiki_work'
$site = 'C:\Users\d5dx\Downloads\Code\YuragiWiki'
$log = "$work\data\log_chain_extra.ps.log"
$gate = "$work\data\log_chain_v7new.ps.log"
function L($m) { Add-Content $log "[$(Get-Date -Format 'HH:mm:ss')] $m" }
L "=== CHAIN-EXTRA launched (waiting CHAIN-V7NEW DONE)"
$deadline = (Get-Date).AddMinutes(150)
$ok = $false
while ((Get-Date) -lt $deadline) {
  if ((Get-Content $gate -Raw -ErrorAction SilentlyContinue) -match 'CHAIN-V7NEW DONE') { $ok = $true; break }
  if ((Get-Content $gate -Raw -ErrorAction SilentlyContinue) -match 'ABORT') { L "v7new chain ABORT, exit"; exit 1 }
  Start-Sleep -Seconds 120
}
if (-not $ok) { L "TIMEOUT waiting v7new chain"; exit 1 }
L "v7new chain DONE confirmed"
$py = (Get-Command python).Source

Set-Location $work
L "extra absorb start"
& $py scripts\extra_absorb_split_leaves.py *>> $log
L "absorb rc=$LASTEXITCODE"
L "gate check start"
& $py scripts\check_leaf_gate.py 18781 *>> $log
L "gate rc=$LASTEXITCODE"
if ($LASTEXITCODE -ne 0) { L "=== CHAIN-EXTRA ABORT gate-fail"; exit 1 }

L "publish2 start"
& $py scripts\publish_yuragi_site.py *>> "$work\data\pub_extra.log"
L "publish2 rc=$LASTEXITCODE"
if ($LASTEXITCODE -ne 0) { L "=== CHAIN-EXTRA ABORT publish-fail"; exit 1 }

L "frontmatter gate start"
& $py scripts\check_yuragi_frontmatter.py *>> $log
L "frontmatter rc=$LASTEXITCODE"
if ($LASTEXITCODE -ne 0) { L "=== CHAIN-EXTRA ABORT frontmatter-fail"; exit 1 }

& $py scripts\linkfix_yuragi.py > "$work\data\linkfix1_extra.log" 2>&1
& $py scripts\linkfix_yuragi.py > "$work\data\linkfix2_extra.log" 2>&1
L "linkfix done"

L "qbuild start"
Set-Location $site
$node = (Get-Command node).Source
& $node quartz\bootstrap-cli.mjs build *> "$work\data\qbuild_extra.log"
L "qbuild rc=$LASTEXITCODE"
if ($LASTEXITCODE -ne 0) { L "=== CHAIN-EXTRA ABORT qbuild-fail"; exit 1 }

git add -A
git commit -q -m "system: EXTRA absorb 4 split leaves -> subject leaves (v89 residual 11 SKIP lane)"
git push -q origin main
L "site push rc=$LASTEXITCODE"

Set-Location $work
git add -A
git commit -q -m "system: EXTRA absorb lane script + state (v89 residual SKIP leaves)"
git push -q origin main
L "work push rc=$LASTEXITCODE"
L "=== CHAIN-EXTRA DONE"
