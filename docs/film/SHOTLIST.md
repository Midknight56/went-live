# Went Live film: shot list

Captions: `docs/film/went-live.srt` (32 lines, 2:50). Every shot is tied to caption lines by number. The machine copy is `docs/film/shots.json`; the film is made with a separate film system.
Only our own screens and AWS screens. Account numbers show first 4 and last 4 digits. The showcase switch is on. No third party marks. No other company is named or shown.

## One world (the choice)

The film runs in the showcase world (the board with Harbour Loom Foods and three more deals). The real part is ONE short block of its own, shots S4 to S9, and a caption opens it ("This is a real stack in our own AWS account.") and a caption closes it ("Now a deal that is ready for your yes."), so the viewer reads two deals, never one deal that changes. The real block shows a different company name from the showcase deals. No caption says the Launched stage was accepted by AWS.

- World real: the real stack `wentlive-a`, the real Sandbox record, the real agent answer (one message), AWS's real words about the missing solution.
- World synthetic: our in memory stand in. S11 to S14 and S16 run on it only because the real Sandbox refuses the Launched stage today (AWS's own text: a valid solution is required, and none can be made in the Sandbox catalog). They carry the mark REFILM: film them again on real data if AWS opens the Sandbox.
- World public: AWS's own pages, read only (S2, S15).

| Shot | Lines | Time | World | Screen and action | Data | Refilm if AWS opens |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | 1 to 2 | 0:00.0 to 0:10.8 | synthetic | The launch board, whole screen, deals still open. The pointer goes to a tile in Proof ready, then one slow zoom on that lane. | The showcase world: four deals, none launched yet. |  |
| S2 | 3 to 3 | 0:10.8 to 0:15.0 | public | AWS's own Services Partner Tiers page, read only, whole screen. It scrolls to the Requirements list and the pointer rests on Experience Requirements, which holds the tier numbers. No zoom. The scroll stops where the page's story pictures stay below the screen. | The live AWS page. The final take loads the real URL. The dry run loads the copy saved on 22 Dec 2026. |  |
| S2b | 4 to 6 | 0:15.0 to 0:29.6 | synthetic | Our launch board, whole screen, with deals still open under Not live and Proof ready. The pointer goes to an open deal. One eased zoom on that deal. The viewer sees the product while the story is told. | The showcase world with open deals. |  |
| S3 | 7 to 9 | 0:29.6 to 0:43.8 | synthetic | The board. The pointer rests on the deal under Not live. One zoom on that lane. | The showcase world: a deal the pipeline has just told Went Live about. |  |
| S4 | 10 to 11 | 0:43.8 to 0:55.0 | real | REAL BLOCK STARTS. The card of the real deal while the real stack is still being created. Zoom on the Proof of go live panel, which reads that there is no proof yet. | The real stack wentlive-a in our own customer account (number masked to first 4 and last 4), created seconds before the shot, and the real Sandbox record tied to it. |  |
| S5 | 12 to 14 | 0:55.0 to 1:11.2 | real | The same card once the stack is up. The pointer goes down the Proof of go live list. One zoom on it. | The proof of the real stack: name, region, status CREATE_COMPLETE, resources, hash. |  |
| S6 | 15 to 15 | 1:11.2 to 1:17.4 | real | The pointer goes to Ask the AWS agent and clicks. The click is real: one agent message is sent. The wait is cut out. | One real agent message (the only one of the film). |  |
| S7 | 16 to 17 | 1:17.4 to 1:29.0 | real | The agent's real answer under its label. The pointer clicks Show all, then one zoom on the answer. | The real agent's answer on the real record. |  |
| S8 | 18 to 19 | 1:29.0 to 1:39.4 | real | The What would change table. Scroll to it, then one zoom on the Stage row. | Stage before and after, close date, customer account, next steps, from the real record. |  |
| S9 | 20 to 20 | 1:39.4 to 1:46.4 | real | REAL BLOCK ENDS. The amber box that lists what AWS also needs. One zoom on it. | The words of the real Selling API and the real agent about the solution. |  |
| S10 | 21 to 23 | 1:46.4 to 1:59.4 | synthetic | BACK IN THE SHOWCASE WORLD. The card of a deal that is ready for a yes (the caption says so). The Your decision box. The pointer clicks the name field, a name is typed, and the pointer rests on Approve. It does not click. | The showcase world: a deal in Proof ready. The typed name is a person's name that is not a real person's. |  |
| S11 | 24 to 25 | 1:59.4 to 2:10.6 | synthetic | Click Approve, the wait message, then the card reads Launched with the stamp. | REFILM if AWS opens the Sandbox: the write and read back run on our stand in, because the real Sandbox refuses the Launched stage today. | REFILM |
| S12 | 26 to 26 | 2:10.6 to 2:16.0 | synthetic | The receipt. One zoom on the LAUNCHED stamp. | REFILM if AWS opens the Sandbox: the receipt of a write that ran on our stand in. | REFILM |
| S13 | 27 to 28 | 2:16.0 to 2:24.8 | synthetic | The board with the deal under Launched. One zoom on the arc meter and its tick numbers. | REFILM if AWS opens the Sandbox: the meter counts the launched deal of the stand in. | REFILM |
| S14 | 29 to 29 | 2:24.8 to 2:31.4 | synthetic | The receipt, scrolled to the part for the two follow up answers (funding and next steps). | REFILM if AWS opens the Sandbox: the receipt of the stand in. | REFILM |
| S15 | 30 to 30 | 2:31.4 to 2:37.6 | public | AWS's Services Partner Tiers page again. It scrolls to Requirements, the pointer opens Experience Requirements, and one zoom lands on the 3, 20 and 50 lines that the check read. | The live AWS page, read only. The caption states the result in docs/outside-check.json (5 of 5 matched on 22 Dec 2026). Run tools/outside_check.py again on the day of the final take and use that result. |  |
| S16 | 31 to 32 | 2:37.6 to 2:49.4 | synthetic | The board, whole screen, with a deal under Launched. No zoom. | REFILM if AWS opens the Sandbox: the closing board of the stand in. | REFILM |

## Captions over each kind of shot

- Over a synthetic shot, no caption says "real" or "live" about the data, and none says AWS answered, took, accepted, refused, locked or matched something. A test checks it.
- Over a real or public shot a caption may say what AWS said, because the shot is AWS's own text.
- No label words anywhere (demo, sample, invented, fictional, simulated, synthetic, fake, test, stand in).
- The honest note is outside the film: the About page, the README and the Devpost draft get a short part, "What runs on real data in the film".

## How the shots are made

- Real block: one real deploy and one real agent message are made when the take is started. The stack is created, shot S4 starts within seconds so the card reads not live while the stack builds, then the watch runs, and S5 to S9 follow. In S6 the click is real; the wait for the answer is cut.
- Zoom: whole screen first, then one eased zoom, at most 1.6 times. Scroll is a plain eased scroll.
- S2 and S15 load AWS's public Services Partner Tiers page (read only). The dry run uses the page saved on 22 Dec 2026 instead. The AWS case study page is not a shot: it shows another company's logo and name.
- Live calls are counted by the tool and printed at the end. At most 2 agent messages a minute; this film sends 1.
