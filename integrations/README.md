# Integrations

Went Live needs one message when a deploy finishes: the opportunity id, the customer's AWS account, the stack and the region. The script then waits for the stack (up to 30 minutes, `wentlive watch-stack`) and writes the proof (`wentlive evidence`), so the deal shows under Proof ready when the stack is live.

| File | What it is |
| --- | --- |
| `post-deploy.ps1` | Three commands for a pipeline that runs PowerShell: notify, watch the stack, write the proof. |
| `post-deploy.sh` | The same for a shell pipeline. |
| `eventbridge-rule.json` | An option for teams that do not want a pipeline step. The event pattern was written from general knowledge of the CloudFormation event, not read from an AWS page here. Check it against the CloudFormation guide before you use it. |

The second and third command read the customer's stack through AWS, so the machine that runs the step needs the environment variable `PCKIT_KEY_FILE` (the commands stop with words without it). The launch id lives in Went Live's local record, so the step must use the same data folder as the pages (the environment variable `PCKIT_DATA_DIR`, by default the folder `.pckit` where the command runs): run it on the machine that serves the pages, or on one that shares that folder. If the stack ends in a failed state, or does not finish in 30 minutes, the deal stands under Not live and the step ends with exit code 2.

The rule does not carry an opportunity id, so a person or a lookup must still tie the stack to a deal.
