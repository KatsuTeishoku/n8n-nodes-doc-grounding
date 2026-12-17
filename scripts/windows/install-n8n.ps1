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

& docker exec $script:N8nContainer sh -c 'rm -rf /tmp/doc-grounding-stage'
if ($LASTEXITCODE -ne 0) { throw 'failed to clear the staging directory in the container' }
& docker cp $stage "${script:N8nContainer}:/tmp/doc-grounding-stage"
if ($LASTEXITCODE -ne 0) { throw 'docker cp failed' }

$install = @"
set -e
rm -rf '$($script:CustomDir)'
mkdir -p '$($script:CustomDir)/node_modules'
cp -a /tmp/doc-grounding-stage/. '$($script:CustomDir)/'
ln -sfn /usr/local/lib/node_modules/n8n/node_modules/n8n-workflow '$($script:CustomDir)/node_modules/n8n-workflow'
chown -R node:node '$($script:CustomDir)'
"@
($install -replace "`r", '') | & docker exec -i $script:N8nContainer sh
if ($LASTEXITCODE -ne 0) { throw 'install inside the container failed' }

& docker exec $script:N8nContainer node -e "const p='$($script:CustomDir)/dist/nodes/DocGrounding/DocGrounding.node.js'; const m=require(p); const n=new m.DocGrounding(); if(n.description.name!=='docGrounding') process.exit(2); console.log('class-ok operations='+n.description.properties.find(x=>x.name==='operation').options.length);"
if ($LASTEXITCODE -ne 0) { throw 'the container could not load the node class (n8n-workflow resolve failed)' }

Write-Host '  restarting n8n so it scans /home/node/.n8n/custom'
& docker restart $script:N8nContainer | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'docker restart failed' }
Wait-N8nHealthy -TimeoutSec 150
Write-Host 'INSTALL: OK'
exit 0
