#requires -Version 7.2
# Offline checks. Never read a binding or send API requests.
$ErrorActionPreference='Stop'
$meta=Get-Content -LiteralPath "$PSScriptRoot/project.json" -Raw | ConvertFrom-Json
$index=Get-Content -LiteralPath "$PSScriptRoot/../index.json" -Raw | ConvertFrom-Json
$rows=@($index | Where-Object id -EQ $meta.id)
if($rows.Count -ne 1 -or $rows[0].path -ne $meta.readme -or $rows[0].name -ne $meta.name -or $meta.managedBy -ne 'DIGR'){throw 'Registration mismatch'}
$ask=Join-Path $PSScriptRoot $meta.entrypoints.ask
foreach($model in 'gpt-5.4-nano','gpt-5.4-mini','gpt-6.3-astra'){
    $estimate='独立评审' | & $ask -Estimate -Model $model | ConvertFrom-Json
    if($estimate.model -ne $model -or $estimate.conservative_usd -le 0 -or $estimate.limit -ne 0.25){throw 'Unexpected estimate'}
}
function Assert-Blocked($call,$reason){
    try{ & $call | Out-Null }catch{if($_.Exception.Message -match $reason){return};throw}
    throw "Expected block for $reason"
}
Assert-Blocked {'test' | & $ask -Estimate -MaxUsd 0.00001} 'budget exceeded'
Assert-Blocked {'test' | & $ask} 'private binding'
Assert-Blocked {('sk-'+'x'*30) | & $ask -Estimate} 'possible secret'
Assert-Blocked {'test' | & $ask -Estimate -Model gpt-6.3-astra -Effort none} 'low or higher'
'OpenAI Delegate registration and offline checks passed'
