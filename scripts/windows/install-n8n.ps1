<#
.SYNOPSIS
  Copies the built node into the self-hosted n8n custom directory and restarts n8n.
.DESCRIPTION
  n8n loads every *.node.js file under /home/node/.n8n/custom on startup.
  This does not enable unverified npm community packages.
#>
[CmdletBinding()]
param()
. "$PSScriptRoot\common.ps1"

$nodeJs = Join-Path $script:ProjectRoot 'dist\nodes\DocGrounding\DocGrounding.node.js'
if (-not (Test-Path $nodeJs)) { throw 'Build the node first: .\scripts\windows\build.ps1' }

$state = (& docker inspect -f '{{.State.Status}}' $script:N8nContainer 2>$null | Select-Object -First 1)
if ($state -ne 'running') { throw "container '$($script:N8nContainer)' is not running. Start Project 1 first." }

Write-Section 'Install into n8n'
$stage = Join-Path $env:TEMP 'n8n-nodes-doc-grounding-stage'
if (Test-Path $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
New-Item -ItemType Directory -Path $stage | Out-Null
Copy-Item -LiteralPath (Join-Path $script:ProjectRoot 'package.json') -Destination $stage
Copy-Item -LiteralPath (Join-Path $script:ProjectRoot 'dist') -Destination (Join-Path $stage 'dist') -Recurse

# A new directory each run. /tmp is sticky and this container drops all capabilities,
# so root cannot delete another user's leftover files. Leaving old stages behind is harmless.
$remote = '/tmp/dgstage-' + [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
& docker cp $stage "${script:N8nContainer}:$remote"
if ($LASTEXITCODE -ne 0) { throw 'docker cp of the package failed' }
& docker cp (Join-Path $script:ProjectRoot 'scripts\install-into-container.sh') "${script:N8nContainer}:/tmp/install-doc-grounding.sh"
if ($LASTEXITCODE -ne 0) { throw 'docker cp of the install script failed' }
# Strip CR so a Windows checkout cannot break BusyBox sh.
& docker exec $script:N8nContainer sh -c "tr -d '\r' < /tmp/install-doc-grounding.sh > /tmp/install-doc-grounding-lf.sh && sh /tmp/install-doc-grounding-lf.sh '$remote'"
if ($LASTEXITCODE -ne 0) { throw 'install inside the container failed' }

& docker exec $script:N8nContainer node -e "const p='$($script:CustomDir)/dist/nodes/DocGrounding/DocGrounding.node.js'; const m=require(p); const n=new m.DocGrounding(); if(n.description.name!=='docGrounding') process.exit(2); console.log('class-ok operations='+n.description.properties.find(x=>x.name==='operation').options.length);"
if ($LASTEXITCODE -ne 0) { throw 'the container could not load the node class (n8n-workflow resolve failed)' }

Write-Host '  restarting n8n so it scans /home/node/.n8n/custom'
& docker restart $script:N8nContainer | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'docker restart failed' }
Wait-N8nHealthy -TimeoutSec 150
Write-Host 'INSTALL: OK'
exit 0
