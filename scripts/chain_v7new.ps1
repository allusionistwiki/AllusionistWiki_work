$work = 'C:\Users\d5dx\Downloads\Code\AllusionistWiki_work'
$site = 'C:\Users\d5dx\Downloads\Code\YuragiWiki'
$log = "$work\data\log_chain_v7new.ps.log"
function L($m) { Add-Content $log "[$(Get-Date -Format 'HH:mm:ss')] $m" }
L "=== CHAIN-V7NEW launched"
$py = (Get-Command python).Source

Set-Location $work
L "publish start"
& $py scripts\publish_yuragi_site.py *>> "$work\data\pub_v7new.log"
L "publish rc=$LASTEXITCODE"
if ($LASTEXITCODE -ne 0) { L "=== CHAIN-V7NEW ABORT publish-fail"; exit 1 }

L "frontmatter gate start"
& $py scripts\check_yuragi_frontmatter.py *>> $log
L "frontmatter rc=$LASTEXITCODE"
if ($LASTEXITCODE -ne 0) { L "=== CHAIN-V7NEW ABORT frontmatter-fail"; exit 1 }

L "linkfix pass1 start"
& $py scripts\linkfix_yuragi.py > "$work\data\linkfix1_v7new.log" 2>&1
L "linkfix pass2 start"
& $py scripts\linkfix_yuragi.py > "$work\data\linkfix2_v7new.log" 2>&1
L "linkfix done rc=$LASTEXITCODE"

L "qbuild start"
Set-Location $site
$node = (Get-Command node).Source
& $node quartz\bootstrap-cli.mjs build *> "$work\data\qbuild_v7new.log"
L "qbuild rc=$LASTEXITCODE"
if ($LASTEXITCODE -ne 0) { L "=== CHAIN-V7NEW ABORT qbuild-fail"; exit 1 }

git add -A
git commit -q -m "system: v7new leaf map apply (187 verdicts + fold + depth normalize, GATE_CLEAN 18781/3244)"
if ($LASTEXITCODE -ne 0) { L "site commit rc=$LASTEXITCODE (no changes?)" }
git push -q origin main
L "site push rc=$LASTEXITCODE"

Set-Location $work
git add -A
git commit -q -F "$work\data\v7new_commitmsg.txt"
git push -q origin main
L "work push rc=$LASTEXITCODE"
L "=== CHAIN-V7NEW DONE"
