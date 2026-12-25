# Tell Went Live a deploy finished, wait for the stack to be live, and write the proof. Put this as the last step of your pipeline.
# The step waits up to 30 minutes for the stack (wentlive watch-stack --max-seconds changes that).
# Usage: post-deploy.ps1 -Opportunity O123 -Account 123456789012 -Stack my-stack -Region us-east-2 -RunId $env:BUILD_ID
param(
  [Parameter(Mandatory)][string]$Opportunity,
  [Parameter(Mandatory)][string]$Account,
  [Parameter(Mandatory)][string]$Stack,
  [Parameter(Mandatory)][string]$Region,
  [string]$RunId = ""
)
$launchId = wentlive notify --opportunity $Opportunity --account $Account --stack $Stack --region $Region --run-id $RunId
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
wentlive watch-stack $launchId
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
wentlive evidence $launchId
exit $LASTEXITCODE
