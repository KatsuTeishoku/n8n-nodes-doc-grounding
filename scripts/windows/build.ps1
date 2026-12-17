<#
.SYNOPSIS
  Installs npm dev dependencies, runs the unit tests, and compiles the node.
#>
[CmdletBinding()]
param()
. "$PSScriptRoot\common.ps1"
Set-Location $script:ProjectRoot

Write-Section 'Build'
# n8n-workflow pulls isolated-vm, a native addon this node never calls.
# --ignore-scripts keeps the TypeScript types and skips that compile.
# Skip a fresh install when node_modules is already present: npm ci deletes it
# and Windows file locks (Defender) often make that delete fail.
$tsc = Join-Path $script:ProjectRoot 'node_modules\typescript\bin\tsc'
if (-not (Test-Path $tsc)) {
    if (Test-Path (Join-Path $script:ProjectRoot 'package-lock.json')) {
        & npm ci --ignore-scripts
    } else {
        & npm install --ignore-scripts
    }
    if ($LASTEXITCODE -ne 0) { throw 'npm install failed' }
} else {
    Write-Host '  node_modules already present; skipping npm ci'
}

& npm test
if ($LASTEXITCODE -ne 0) { throw 'unit tests failed' }

if (-not (Test-Path (Join-Path $script:ProjectRoot 'dist\nodes\DocGrounding\DocGrounding.node.js'))) {
    throw 'build did not produce DocGrounding.node.js'
}
Write-Host 'BUILD: OK'
exit 0
