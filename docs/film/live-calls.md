# Live calls made for the pictures and the film

Every run below used our own second AWS account for the customer's stack (stack `wentlive-demo-a` in the first three runs, `wentlive-a` after the role was widened) and the Partner Central Sandbox. Each run created one Sandbox record and one stack, deleted the stack at the end and read the deletion back, and closed the record. A counter on the AWS client library counted the calls from run 4 on. Runs 1 to 3 sent 1 agent message each and were not counted call by call.

| Run | Date (2026) | What it was for | Stacks | Agent messages | AWS API calls |
| --- | --- | --- | ---: | ---: | --- |
| 1 to 3 | 22 Dec | The live pictures of the card and AWS's refusal | 3 | 3 | not counted |
| 4 | 22 Dec | The same pictures again, stack renamed `wentlive-a`, pictures whole | 1 | 1 | 39 |
| 5 | 23 Dec | First take of the film (not used) | 1 | 0 | 20 |
| 6 | 23 Dec | First take of the film (not used) | 1 | 1 | about 28 |
| 7 | 23 Dec | First take of the film (not used) | 1 | 1 | 36 |
| 8 | 23 Dec | The film take, stopped by a recorder fault | 1 | 1 | 32 |
| 9 | 23 Dec | The same, stopped by a recorder fault | 1 | 1 | 32 |
| 10 | 23 Dec | The same, stopped by a recorder fault | 1 | 1 | 34 |
| 11 | 23 Dec | The same: the take used in the first two cuts | 1 | 1 | 36 |
| 12 | 25 Dec | The take used in the third cut (Orchard Row, on the final app copy) | 1 | 1 | 34 |

Total: 12 stacks, 11 agent messages, about 290 counted AWS API calls. One read of the solution list on 23 Dec returned 0 solutions. The tier numbers were read from AWS's own pages by `tools/outside_check.py` on 25 Dec (5 of 5 matched, HTTP 200 on all five); the result file `docs/outside-check.json` carries that date, and caption 30 of the film says "On 25 December".

After run 12 (25 Dec): no more AWS account call, no stack, no agent message. In the third cut of the film (25 Dec 2026) the real block is 0:43.8 to 1:46.4 (shots S4 to S9, captions 10 to 20): it is run 12. Everything else runs on the in memory copy (the board, the decision, the receipt, the meter and the closing board), in a terminal that runs `wentlive notify` and `wentlive status` on the local record, and in a browser that reads three public AWS pages (the Services Partner Tiers page, the ISV Accelerate page and one partner story) without a login.
