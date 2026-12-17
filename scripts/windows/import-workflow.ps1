<#
.SYNOPSIS
  Imports and publishes the Doc Grounding webhook workflow in the Project 1 n8n.
#>
[CmdletBinding()]
param()
. "$PSScriptRoot\common.ps1"

$workflow = Join-Path $script:ProjectRoot 'workflows\doc-grounding-n8n-workflow.json'
if (-not (Test-Path $workflow)) { throw "missing $workflow" }

Write-Section 'Import workflow'
& docker cp $workflow "${script:N8nContainer}:/tmp/doc-grounding-workflow.json"
if ($LASTEXITCODE -ne 0) { throw 'docker cp of the workflow failed' }
& docker exec $script:N8nContainer n8n import:workflow --input=/tmp/doc-grounding-workflow.json
if ($LASTEXITCODE -ne 0) { throw 'n8n import:workflow failed' }
& docker exec $script:N8nContainer n8n publish:workflow --id=$script:WorkflowId
if ($LASTEXITCODE -ne 0) { throw 'n8n publish:workflow failed' }
Write-Host "IMPORT: OK ($($script:WorkflowId))"
Write-Host '  Webhook registration can take 30-60 seconds.'
exit 0
