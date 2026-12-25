# Went Live film: shot list

Captions: `docs/film/went-live.srt` (32 lines, 2:50). Every shot is tied to caption lines by number. The machine copy is `docs/film/shots.json`.
Only our own screens and AWS screens. Account numbers show first 4 and last 4 digits. The showcase switch is on. No third party marks. No other company is named or shown.

## One world (the choice)

The film runs in the showcase world (the board with Harbour Loom Foods and three more deals). The real part is ONE short block of its own, shots S4 to S9, and a caption opens it ("This is a real stack in our own AWS account.") and a caption closes it ("Now a deal that is ready for your yes."), so the viewer reads two deals, never one deal that changes. The real block shows a different company name from the showcase deals. No caption says the Launched stage was accepted by AWS.

- World real: the real stack `wentlive-a`, the real Sandbox record, the real agent answer (one message), AWS's real words about the missing solution.
- World synthetic: our in memory stand in. S11 to S14 and S16b run on it only because the real Sandbox refuses the Launched stage today (AWS's own text: a valid solution is required, and none can be made in the Sandbox catalog). They carry the mark REFILM: film them again on real data if AWS opens the Sandbox.
- World public: AWS's own pages, read only (S2, S2b, S15, S16). On AWS's story page (S2b, S16) every other company's name is covered by an ink bar and its logo is hidden, and the sentence that the caption tells is marked.

| Shot | Lines | Time | World | Screen and action | Data | Refilm if AWS opens |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | 1 to 2 | 0:00.0 to 0:10.8 | synthetic | The launch board, whole screen, deals still open. The pointer goes to a tile in Proof ready, then one slow zoom on that lane. | The showcase world: four deals, none launched yet. |  |
| S2 | 3 to 3 | 0:10.8 to 0:15.0 | public | AWS's own Services Partner Tiers page, read only, whole screen. It scrolls to the Requirements list, the pointer opens Experience Requirements, and the Launched Opportunities lines (3, 20 and 50) are marked. No zoom. | The live AWS page. The final take loads the real URL. The dry run loads the copy saved on 22 Dec 2026. |  |
| S2b | 4 to 6 | 0:15.0 to 0:29.6 | public | AWS's own Success Stories page, read only, whole screen, with every other company's name covered by an ink bar and its logo hidden (the page's other words stay as they are). The sentence that the caption tells is marked, one after the other: the partner tier, then the reps who avoided entering deals, then the outdated records. The rest of the page is blurred. | The live AWS page. The final take loads the real URL. No other company's name or logo can be read in any frame (the take stops if a covered name is on the page). |  |
| S3 | 7 to 8 | 0:29.6 to 0:39.2 | synthetic | A plain terminal window in the app's colours. The deploy pipeline's command, wentlive notify, is typed with its opportunity, account variable, stack and region, and its answer (the launch id) shows. Then wentlive status lists the launch under noticed, with the account masked. | The commands and their answers are real: they were run by the film tool in the showcase world's copy of the code, on a data folder of their own. These two commands use only the local record, so no AWS call is made. |  |
| S3b | 9 to 9 | 0:39.2 to 0:43.8 | synthetic | The board. The pointer rests on the title of the Not live lane, with no click. One zoom on that lane. | The showcase world: a deal the pipeline has just told Went Live about. |  |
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
| S14 | 29 to 29 | 2:24.8 to 2:31.4 | synthetic | The receipt, scrolled to the What changed table: every field before and after. One zoom on it. | REFILM if AWS opens the Sandbox: the receipt of the stand in. | REFILM |
| S15 | 30 to 30 | 2:31.4 to 2:37.6 | public | AWS's Services Partner Tiers page again. It scrolls to Requirements, the pointer opens Experience Requirements, and the 3, 20 and 50 lines are marked. Then AWS's ISV Accelerate page, read only, with the two lines marked (a minimum of 5 launched and of 15 qualified opportunities in 12 months) and one zoom on them. These are the five numbers that the caption names. | The live AWS page, read only. The caption states the result in docs/outside-check.json (5 of 5 matched on 22 Dec 2026). Run tools/outside_check.py again on the day of the final take and use that result. |  |
| S16 | 31 to 31 | 2:37.6 to 2:43.0 | public | AWS's own Success Stories page again, read only, names covered as in S2b. The headline's words about 2,400 hours a year are marked. The rest of the page is blurred. | The live AWS page. The caption says it was that partner's own automation. No other company's name or logo can be read. |  |
| S16b | 32 to 32 | 2:43.0 to 2:49.4 | synthetic | The board, whole screen, with a deal under Launched. No zoom. | REFILM if AWS opens the Sandbox: the closing board of the stand in. | REFILM |

## Captions over each kind of shot

- Over a synthetic shot, no caption says "real" or "live" about the data, and none says AWS answered, took, accepted, refused, locked or matched something. A test checks it.
- Over a real or public shot a caption may say what AWS said, because the shot is AWS's own text.
- No label words anywhere (demo, sample, invented, fictional, simulated, synthetic, fake, test, stand in).
- The honest note is outside the film: the About page and the README get a short part, "What runs on real data in the film".

## How the shots are made

- Real block (kept as it was filmed on 23 Dec 2026): one real deploy and one real agent message were made when the take was started. The stack is created, shot S4 starts within seconds so the card reads not live while the stack builds, then the watch runs, and S5 to S9 follow. In S6 the click is real; the wait for the answer is cut.
- Zoom: whole screen first, then one eased zoom, at most 1.6 times. Scroll is a plain eased scroll.
- S2, S2b, S15 and S16 load AWS's own public pages (the Services Partner Tiers page, the ISV Accelerate page and one Success Stories page), read only, no login. On the story page the take covers every other company's name and hides its logo before the first frame, and stops if a covered name is still on the page. The marks are drawn on top of the page's own words, which are not changed.
- Live calls are counted by the tool and printed at the end. At most 2 agent messages a minute; this film sends 1.
