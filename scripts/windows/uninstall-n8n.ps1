<#
.SYNOPSIS
  Removes the Doc Grounding node from the n8n custom directory and restarts n8n.
#>
[CmdletBinding()]
param()
. "$PSScriptRoot\common.ps1"
Write-Section 'Uninstall'
& docker exec $script:N8nContainer sh -c "rm -rf '$($script:CustomDir)'"
if ($LASTEXITCODE -ne 0) { throw 'failed to remove the custom node directory' }
& docker restart $script:N8nContainer | Out-Null
Wait-N8nHealthy -TimeoutSec 150
Write-Host 'UNINSTALL: OK (workflows remain in the n8n database; the node type will fail until you install again)'
exit 0
