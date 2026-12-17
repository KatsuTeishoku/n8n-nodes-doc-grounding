<#
.SYNOPSIS
  Builds the node, installs it into self-hosted n8n, publishes the workflow, and checks live webhook results.
#>
[CmdletBinding()]
param(
    [switch]$SkipInstall
)
. "$PSScriptRoot\common.ps1"

$pass = 0
$fail = 0
function Pass([string]$Message) { $script:pass++; Write-Host "  [PASS] $Message" }
function Fail([string]$Message) { $script:fail++; Write-Host "  [FAIL] $Message" -ForegroundColor Red }

$evidence = Join-Path $script:ProjectRoot 'test-evidence'
New-Item -ItemType Directory -Force -Path $evidence | Out-Null
$log = Join-Path $evidence 'verify-output.txt'
Start-Transcript -Path $log -Force | Out-Null

try {
    Write-Section '1. Host tools'
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'setup.ps1')
    if ($LASTEXITCODE -eq 0) { Pass 'setup.ps1' } else { Fail 'setup.ps1' }

    Write-Section '2. Unit tests and build'
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'build.ps1')
    if ($LASTEXITCODE -eq 0) { Pass 'build.ps1 (unit tests)' } else { Fail 'build.ps1 (unit tests)' }

    $pkg = Get-Content -Raw -LiteralPath (Join-Path $script:ProjectRoot 'package.json') | ConvertFrom-Json
    if ($pkg.n8n.nodes -contains 'dist/nodes/DocGrounding/DocGrounding.node.js') { Pass 'package.json n8n.nodes entry' } else { Fail 'package.json n8n.nodes entry' }
    if ($pkg.keywords -contains 'n8n-community-node-package') { Pass 'community node keyword' } else { Fail 'community node keyword' }

    $wf = Get-Content -Raw -LiteralPath (Join-Path $script:ProjectRoot 'workflows\doc-grounding-n8n-workflow.json') | ConvertFrom-Json
    $customNodes = @($wf.nodes | Where-Object { $_.type -eq 'CUSTOM.docGrounding' })
    if ($customNodes.Count -eq 4) { Pass 'workflow has 4 Doc Grounding nodes' } else { Fail "workflow node count $($customNodes.Count)" }
    if ($wf.id -eq $script:WorkflowId) { Pass 'workflow id' } else { Fail 'workflow id' }

    Write-Section '3. Install and publish'
    if (-not $SkipInstall) {
        & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'install-n8n.ps1')
        if ($LASTEXITCODE -eq 0) { Pass 'install-n8n.ps1' } else { Fail 'install-n8n.ps1' }
        & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'import-workflow.ps1')
        if ($LASTEXITCODE -eq 0) { Pass 'import-workflow.ps1' } else { Fail 'import-workflow.ps1' }
    } else {
        Pass 'install skipped by flag'
        Pass 'import skipped by flag'
    }

    $loaded = (& docker exec $script:N8nContainer sh -c "test -f '$($script:CustomDir)/dist/nodes/DocGrounding/DocGrounding.node.js' && echo yes")
    if ($loaded -eq 'yes') { Pass 'node file is in the n8n custom directory' } else { Fail 'node file missing in the container' }

    $health = (& docker inspect -f '{{.State.Health.Status}}' $script:N8nContainer | Select-Object -First 1)
    if ($health -eq 'healthy') { Pass 'n8n healthy after install' } else { Fail "n8n health is $health" }

    Write-Section '4. Live webhooks'
    $handbook = [System.IO.File]::ReadAllText((Join-Path $script:ProjectRoot 'sample-docs\leave-policy.md'))
    $cases = @(
        @{
            Name = 'grounded PTO answer'
            Body = @{
                source = 'leave-policy.md'
                text = $handbook
                question = 'How many PTO days do full-time employees earn?'
                answer = 'Regular full-time employees earn 18 PTO days per year [1].'
            }
            Expect = 'grounded'
        },
        @{
            Name = 'refusal'
            Body = @{
                source = 'leave-policy.md'
                text = $handbook
                question = 'What is the guest Wi-Fi password?'
                answer = "I don't have that in the provided documents."
            }
            Expect = 'refusal'
        },
        @{
            Name = 'invalid citation removed'
            Body = @{
                source = 'leave-policy.md'
                text = $handbook
                question = 'How many PTO days do full-time employees earn?'
                answer = 'They get 18 days [9].'
            }
            Expect = 'invalid'
        }
    )

    $live = @()
    $payloadDir = Join-Path $evidence 'tmp'
    New-Item -ItemType Directory -Force -Path $payloadDir | Out-Null
    foreach ($case in $cases) {
        $file = Join-Path $payloadDir ($case.Name -replace '[^a-z0-9]+', '-')
        $file = "$file.json"
        $json = $case.Body | ConvertTo-Json -Compress -Depth 6
        [System.IO.File]::WriteAllText($file, $json)
        $ok = $false
        $lastBody = ''
        $lastCode = '0'
        $elapsed = 0
        $deadline = (Get-Date).AddSeconds(90)
        do {
            $sw = [Diagnostics.Stopwatch]::StartNew()
            $raw = & curl.exe -k -sS -m 30 -w "`n%{http_code}" -X POST "https://localhost:8443/webhook/doc-grounding" -H "Content-Type: application/json" --data-binary "@$file" 2>&1
            $sw.Stop()
            $text = ($raw | Out-String).Trim()
            $lines = $text -split "`r?`n"
            $lastCode = $lines[-1].Trim()
            if ($lines.Length -gt 1) { $lastBody = ($lines[0..($lines.Length - 2)] -join "`n") } else { $lastBody = '' }
            $elapsed = [math]::Round($sw.Elapsed.TotalMilliseconds, 1)
            if ($lastCode -eq '200') { $ok = $true; break }
            Start-Sleep -Seconds 5
        } while ((Get-Date) -lt $deadline)

        $parsed = $null
        try { $parsed = $lastBody | ConvertFrom-Json } catch { $parsed = $null }
        if ($parsed -is [string]) {
            try { $parsed = $parsed | ConvertFrom-Json } catch { $parsed = $null }
        }

        $caseOk = $false
        $detail = "HTTP $lastCode in $elapsed ms"
        if ($ok -and $parsed) {
            if ($case.Expect -eq 'grounded' -and $parsed.grounded -eq $true -and $parsed.citations.Count -ge 1 -and $parsed.cleaned_answer -match '18') {
                $caseOk = $true
                $detail = "$detail grounded section=$($parsed.citations[0].section)"
            } elseif ($case.Expect -eq 'refusal' -and $parsed.grounded -eq $false -and $parsed.refusal -eq $true) {
                $caseOk = $true
                $detail = "$detail refusal"
            } elseif ($case.Expect -eq 'invalid' -and $parsed.invalid_removed -ge 1 -and $parsed.grounded -eq $false -and $parsed.cleaned_answer -notmatch '\[9\]') {
                $caseOk = $true
                $detail = "$detail invalid_removed=$($parsed.invalid_removed)"
            } else {
                $detail = "$detail body=$lastBody"
            }
        } else {
            $detail = "$detail body=$lastBody"
        }
        if ($caseOk) { Pass "$($case.Name): $detail" } else { Fail "$($case.Name): $detail" }
        $live += [ordered]@{
            name = $case.Name
            http = $lastCode
            ms = $elapsed
            pass = $caseOk
            grounded = if ($parsed) { $parsed.grounded } else { $null }
            refusal = if ($parsed) { $parsed.refusal } else { $null }
            invalid_removed = if ($parsed) { $parsed.invalid_removed } else { $null }
            section = if ($parsed -and $parsed.citations -and $parsed.citations.Count -gt 0) { $parsed.citations[0].section } else { $null }
        }
    }

    Write-Section '5. Benchmark'
    & node (Join-Path $script:ProjectRoot 'scripts\benchmark.js')
    if ($LASTEXITCODE -eq 0) { Pass 'benchmark.js' } else { Fail 'benchmark.js' }

    $mem = (& docker stats $script:N8nContainer --no-stream --format '{{.MemUsage}}' | Select-Object -First 1)
    Pass "n8n memory sample: $mem"

    $live | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $evidence 'live-results.json') -Encoding utf8
    @{ n8n_memory = $mem; measured_at = (Get-Date).ToString('o') } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $evidence 'n8n-memory.json') -Encoding utf8
}
finally {
    Stop-Transcript | Out-Null
}

Write-Host ''
$total = $pass + $fail
Write-Host "RESULT: $pass/$total passed, $fail failed"
if ($fail -gt 0) { exit 1 }
exit 0
