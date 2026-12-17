# common.ps1 - shared helpers for Windows PowerShell 5.1 and PowerShell 7.
$ErrorActionPreference = 'Stop'

$script:ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$script:NodeName = 'n8n-nodes-doc-grounding'
$script:WorkflowId = 'docground00000004'
$script:N8nContainer = 'n8n'
$script:CustomDir = "/home/node/.n8n/custom/$($script:NodeName)"

function Invoke-Dk {
    & docker @args
    if ($LASTEXITCODE -ne 0) { throw "docker exited with code $LASTEXITCODE" }
}

function Write-Section([string]$Title) {
    Write-Host ''
    Write-Host "== $Title =="
}

function Wait-N8nHealthy {
    param([int]$TimeoutSec = 120)
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    do {
        Start-Sleep -Seconds 3
        $status = (& docker inspect -f '{{.State.Health.Status}}' $script:N8nContainer 2>$null | Select-Object -First 1)
        if ($status -eq 'healthy') { return }
    } while ((Get-Date) -lt $deadline)
    throw "n8n did not become healthy within $TimeoutSec seconds (last status: $status)"
}
