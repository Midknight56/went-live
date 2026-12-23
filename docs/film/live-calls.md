# Live calls made for the pictures and the film

Every run below used our own second AWS account for the customer's stack (stack `wentlive-demo-a` in the first three runs, `wentlive-a` after the role was widened) and the Partner Central Sandbox. Each run created one Sandbox record and one stack, deleted the stack at the end and read the deletion back, and closed the record. A counter on the AWS client library counted the calls from run 4 on. Runs 1 to 3 sent 1 agent message each and were not counted call by call.

| Run | Date (2026) | What it was for | Stacks | Agent messages | AWS API calls |
| --- | --- | --- | ---: | ---: | --- |
| 1 to 3 | 22 Dec | The live pictures of the card and AWS's refusal | 3 | 3 | not counted |
| 4 | 22 Dec | The same pictures again, stack renamed `wentlive-a`, pictures whole | 1 | 1 | 39 |
| 5 | 23 Dec | First take of the film (not used) | 1 | 0 | 20 |
| 6 | 23 Dec | First take of the film (not used) | 1 | 1 | about 28 |
| 7 | 23 Dec | First take of the film (not used) | 1 | 1 | 36 |
| 8 | 23 Dec | Film to the film standard, stopped by a recorder fault | 1 | 1 | 32 |
| 9 | 23 Dec | The same, stopped by a recorder fault | 1 | 1 | 32 |
| 10 | 23 Dec | The same, stopped by a recorder fault | 1 | 1 | 34 |
| 11 | 23 Dec | The same: the take used in the film | 1 | 1 | 36 |

Total: 11 stacks, 10 agent messages, about 260 counted AWS API calls. One read of the solution list on 23 Dec returned 0 solutions. The tier numbers were read from AWS's own pages by `tools/outside_check.py` on 23 Dec (5 of 5 matched).
