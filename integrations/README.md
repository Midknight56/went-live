# Integrations

Went Live needs one message when a deploy finishes: the opportunity id, the customer's AWS account, the stack and the region.

| File | What it is |
| --- | --- |
| `post-deploy.ps1` | One line for a pipeline that runs PowerShell. |
| `post-deploy.sh` | The same for a shell pipeline. |
| `eventbridge-rule.json` | An option for teams that do not want a pipeline step. The event pattern was written from general knowledge of the CloudFormation event, not read from an AWS page here. Check it against the CloudFormation guide before you use it. |

The rule does not carry an opportunity id, so a person or a lookup must still tie the stack to a deal.
