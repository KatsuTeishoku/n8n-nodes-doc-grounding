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
# Import deactivates the workflow. If a previous publish is still active, clear it
# first: n8n 3 refuses to republish from the CLI while a version is already active.
& docker exec $script:N8nContainer n8n unpublish:workflow --id=$script:WorkflowId
if ($LASTEXITCODE -ne 0) { Write-Host '  unpublish skipped or failed (continuing to import)' }
& docker exec $script:N8nContainer n8n import:workflow --input=/tmp/doc-grounding-workflow.json
if ($LASTEXITCODE -ne 0) { throw 'n8n import:workflow failed' }
& docker exec $script:N8nContainer n8n publish:workflow --id=$script:WorkflowId
if ($LASTEXITCODE -ne 0) { throw 'n8n publish:workflow failed' }
Write-Host '  restarting n8n so the published webhook is registered with the custom node loaded'
& docker restart $script:N8nContainer | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'docker restart after publish failed' }
Wait-N8nHealthy -TimeoutSec 150
Write-Host "IMPORT: OK ($($script:WorkflowId))"
exit 0
