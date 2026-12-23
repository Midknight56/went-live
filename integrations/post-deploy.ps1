# Tell Went Live a deploy finished. Put this as the last step of your pipeline.
# Usage: post-deploy.ps1 -Opportunity O123 -Account 123456789012 -Stack my-stack -Region us-east-2 -RunId $env:BUILD_ID
param(
  [Parameter(Mandatory)][string]$Opportunity,
  [Parameter(Mandatory)][string]$Account,
  [Parameter(Mandatory)][string]$Stack,
  [Parameter(Mandatory)][string]$Region,
  [string]$RunId = ""
)
wentlive notify --opportunity $Opportunity --account $Account --stack $Stack --region $Region --run-id $RunId
