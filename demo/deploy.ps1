# Deploy the small demo stack into a customer account, then tell Went Live and watch the stack.
# No account numbers are kept in this file. Pass them, or set WENTLIVE_ACCOUNT_A and WENTLIVE_ACCOUNT_B.
#   demo\deploy.ps1 -Customer A -Version 1.0.0 -OpportunityId O123
#   demo\deploy.ps1 -Customer A -Teardown
param(
  [Parameter(Mandatory)][ValidateSet('A','B')][string]$Customer,
  [string]$Version = '1.0.0',
  [string]$OpportunityId = '',
  [string]$AccountA = $env:WENTLIVE_ACCOUNT_A,
  [string]$AccountB = $env:WENTLIVE_ACCOUNT_B,
  [string]$RunId = ("manual-" + (Get-Date -Format 'yyyyMMddHHmmss')),
  [switch]$Teardown
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
$account = if ($Customer -eq 'A') { $AccountA } else { $AccountB }
if (-not $account) { throw "Give the account for customer $Customer (-AccountA or -AccountB)." }

if ($Teardown) {
  & $py -m went_live.demo_deploy teardown --customer $Customer --account $account
  exit $LASTEXITCODE
}
if (-not $OpportunityId) { throw "Give -OpportunityId." }

$out = & $py -m went_live.demo_deploy deploy --customer $Customer --version $Version --account $account
if ($LASTEXITCODE -ne 0) { throw "The deploy step failed." }
$info = $out | Select-Object -Last 1 | ConvertFrom-Json
$launch = & (Join-Path $root '.venv\Scripts\wentlive.exe') notify --opportunity $OpportunityId --account $account `
  --stack $info.stack_id --region $info.region --run-id $RunId
Write-Host "Launch $launch"
& (Join-Path $root '.venv\Scripts\wentlive.exe') watch-stack $launch
