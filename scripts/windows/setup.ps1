<#
.SYNOPSIS
  Checks the tools required to build and install the Doc Grounding node on Windows 11.
#>
[CmdletBinding()]
param()
. "$PSScriptRoot\common.ps1"

$fail = 0
function Pass([string]$Message) { Write-Host "  [PASS] $Message" }
function Fail([string]$Message) { $script:fail++; Write-Host "  [FAIL] $Message" -ForegroundColor Red }

Write-Section 'Pre-flight'
Write-Host ("  PowerShell {0}" -f $PSVersionTable.PSVersion)

if (Get-Command node -ErrorAction SilentlyContinue) {
    $nodeVersion = (& node -p "process.versions.node")
    $major = [int]($nodeVersion.Split('.')[0])
    if ($major -ge 20) { Pass "Node.js $nodeVersion" } else { Fail "Node.js $nodeVersion is older than 20" }
} else {
    Fail 'node was not found. Install Node.js 20 LTS or newer.'
}

if (Get-Command npm -ErrorAction SilentlyContinue) {
    $npmVersion = (& npm -v)
    Pass "npm $npmVersion"
} else {
    Fail 'npm was not found. It ships with Node.js.'
}

if (Get-Command docker -ErrorAction SilentlyContinue) {
    & docker version --format '{{.Server.Version}}' *> $null
    if ($LASTEXITCODE -eq 0) { Pass 'Docker engine is running' } else { Fail 'Docker CLI exists but the engine is not reachable. Start Docker Desktop.' }
} else {
    Fail 'docker was not found. Install Docker Desktop.'
}

$n8nState = (& docker inspect -f '{{.State.Status}}' $script:N8nContainer 2>$null | Select-Object -First 1)
if ($n8nState -eq 'running') { Pass "container '$($script:N8nContainer)' is running" } else { Fail "container '$($script:N8nContainer)' is not running. Start Project 1 first." }

$n8nVersion = (& docker exec $script:N8nContainer n8n --version 2>$null | Select-Object -First 1)
if ($n8nVersion) { Pass "n8n $n8nVersion" } else { Fail 'could not read the n8n version' }

$drive = Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Root -and $script:ProjectRoot.StartsWith($_.Root) } | Sort-Object { $_.Root.Length } -Descending | Select-Object -First 1
if ($drive -and $drive.Free -gt 500MB) { Pass ("free disk {0:N1} GB" -f ($drive.Free / 1GB)) } else { Fail 'less than 500 MB free on the project drive' }

Write-Host ''
if ($fail -gt 0) {
    Write-Host "SETUP: FAILED ($fail)" -ForegroundColor Red
    exit 1
}
Write-Host 'SETUP: OK'
exit 0
