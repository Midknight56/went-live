# Went Live: test log

Each entry: the date, the command, the result in numbers.

- 2026-12-22 05:11 UTC. intake and db. RED. `pytest -q tests/unit/test_intake.py`: 1 failed, 7 errors in 0.69s

- 2026-12-22 05:12 UTC. intake and db. GREEN. `pytest -q tests/unit/test_intake.py`: 8 passed in 0.77s

- 2026-12-22 05:12 UTC. intake and db (with retry case). GREEN. `pytest -q tests/unit/test_intake.py`: 9 passed in 0.98s

- 2026-12-22 05:12 UTC. evidence. RED. `pytest -q tests/unit/test_evidence.py`: 6 failed in 0.84s

- 2026-12-22 05:12 UTC. evidence. GREEN. `pytest -q tests/unit/test_evidence.py`: 6 passed in 0.84s

- 2026-12-22 05:13 UTC. requirements. RED. `pytest -q tests/unit/test_requirements.py`: 14 failed in 0.20s

- 2026-12-22 05:13 UTC. requirements. GREEN. `pytest -q tests/unit/test_requirements.py`: 1 failed, 13 passed in 0.12s

- 2026-12-22 05:14 UTC. requirements. GREEN. `pytest -q tests/unit/test_requirements.py`: 15 passed in 0.10s

- 2026-12-22 05:14 UTC. tiers. RED. `pytest -q tests/unit/test_tiers.py`: 8 failed in 0.18s

- 2026-12-22 05:14 UTC. tiers. GREEN. `pytest -q tests/unit/test_tiers.py`: 8 passed in 0.42s

- 2026-12-22 05:15 UTC. agent steps and apply. RED. `pytest -q tests/unit/test_agent_and_apply.py`: 23 failed in 1.74s

- 2026-12-22 05:17 UTC. agent steps and apply. GREEN. `pytest -q tests/unit/test_agent_and_apply.py`: 23 passed in 16.51s

- 2026-12-22 05:17 UTC. all unit tests so far. GREEN. `pytest -q tests/unit`: 61 passed in 4.97s

- 2026-12-22 05:18 UTC. demo deploy helper. RED. `pytest -q tests/unit/test_demo_deploy.py`: 7 failed, 1 passed in 0.97s

- 2026-12-22 05:18 UTC. demo deploy helper. GREEN. `pytest -q tests/unit/test_demo_deploy.py`: 8 passed in 0.92s

- 2026-12-22 05:22 UTC. web pages and command line (run against an empty app). RED. `pytest -q tests/unit/test_web.py tests/unit/test_cli.py`: 15 failed, 6 passed in 6.87s

- 2026-12-22 05:22 UTC. web pages and command line. GREEN. `pytest -q tests/unit/test_web.py tests/unit/test_cli.py`: 3 failed, 18 passed in 4.87s

- 2026-12-22 05:22 UTC. web pages and command line (fixed). GREEN. `pytest -q tests/unit`: 90 passed in 5.66s

- 2026-12-22 05:26 UTC. browser tests (run against an empty app). RED. `pytest -q tests/e2e`: 8 failed, 8 errors in 157.03s (0:02:37)

- 2026-12-22 05:28 UTC. browser tests. GREEN. `pytest -q tests/e2e`: 8 passed in 7.33s

- 2026-12-22 05:29 UTC. contract tests on the stand in. GREEN. `pytest -q tests/contract`: 3 passed in 0.36s
- 2026-12-22 05:31 UTC. contract tests on the real Sandbox. GREEN. `PCKIT_CONTRACT_LIVE=yes pytest -q tests/contract`: 6 passed in 33.90s (the 3 stand in checks and the same 3 on the Sandbox; 0 agent messages; the first live try failed on two enum values and was fixed from the service's own list).

- 2026-12-22 05:31 UTC. unit after the enum fix. GREEN. `pytest -q tests/unit tests/contract`: 94 passed in 6.62s
- 2026-12-22 05:32 UTC. live smoke on the real Sandbox (tools/live_smoke.py). RESULT. One fictional opportunity made and approved by the Sandbox's AWS side. 1 agent message of 3. The agent answered with its gaps. After the yes, AWS refused the update and the card path printed its exact words: relatedEntityIdentifiers.solutions needs a valid solution. State failed, nothing marked Launched.

- 2026-12-22 05:33 UTC. wording tests (a bad line was added to the readme for this run). RED. `pytest -q tests/test_wording.py`: 1 failed, 1 passed in 0.16s

- 2026-12-22 05:33 UTC. wording tests. GREEN. `pytest -q tests/test_wording.py`: 2 passed in 0.11s

- 2026-12-22 05:36 UTC. WHOLE GATE. GREEN. `python tools/gate.py` (no game running; the Epic launcher parts are not games): lint ok, unit ok, contract on the stand in ok, browser tests ok, live smoke ok (1 agent message of 3; AWS refused the Launched update with its own words about the solution).

- 2026-12-22 05:52 UTC. Part 2. RED then GREEN. Field names break only at a dot (a test with the break mark escaped failed; fixed), audit for cut text, sideways scroll and touch targets under 44 px on every page at 390 wide, a long AWS refusal on the phone, the About page. Whole gate without the live smoke: GATE: GREEN.
- 2026-12-22 05:52 UTC. Real deploy. Stack wentlive-demo-a deployed in us-east-2 in a customer account through the demo deploy role, watched (live), record written from the real stack, agent asked on a real Sandbox opportunity, AWS refused Launched (valid solution), stack deleted. describe_stacks after the delete: "Stack with id wentlive-demo-a does not exist".

- 2026-12-22 05:56 UTC. Kit moved to v0.1.1. Four meter tests failed first (the stand in now wants a unique partner opportunity identifier); the test helper now gives each record its own. Whole gate: GREEN (94 unit and wording, 3 contract, 12 browser, live smoke ok with 1 agent message).

- 2026-12-22 05:57 UTC. part 3: mask agent text, safe rich text, agent lead. RED. `pytest -q tests/unit/test_richtext.py tests/unit/test_web.py tests/unit/test_requirements.py`: 1 error in 1.43s

- 2026-12-22 05:57 UTC. part 3: mask agent text (web tests alone). RED. `pytest -q tests/unit/test_web.py tests/unit/test_requirements.py`: 3 failed, 34 passed in 11.75s

- 2026-12-22 05:59 UTC. part 3: mask agent text, safe rich text, agent lead. GREEN. `pytest -q tests/unit tests/test_wording.py`: 106 passed in 32.73s

- 2026-12-22 05:59 UTC. part 3: invented team member. GREEN. `pytest -q tests/unit/test_web.py`: 21 passed in 5.49s

- 2026-12-22 06:04 UTC. Part 3. RED then GREEN for the mask, the safe rich text and the agent lead (red lines above). The invented team member tests were written with the change, not shown red first. Whole gate without the live smoke: GATE: GREEN.

- 2026-12-22 06:14 UTC. kit mask v0.1.2: grouped numbers in agent and AWS error text. RED. `pytest -q tests/unit/test_web.py tests/unit/test_cli.py`: 2 failed, 27 passed in 5.96s

- 2026-12-22 06:16 UTC. kit mask v0.1.2 (blocker text now masked too). GREEN. `pytest -q tests/unit tests/test_wording.py`: 111 passed in 10.15s

- 2026-12-22 06:35 UTC. retire helper. RED. `pytest -q tests/unit/test_retire.py`: 6 failed in 0.49s

- 2026-12-22 06:35 UTC. retire helper. GREEN. `pytest -q tests/unit/test_retire.py`: 6 passed in 0.88s

- 2026-12-22 06:42 UTC. Kit v0.1.3 and retire helper. RED (6 failed against an empty function) then GREEN. Live contract run on the Sandbox: 6 passed, records retired by the fixture. Whole gate without the live smoke: GATE: GREEN.

- 2026-12-22 UTC. cut values in table cells. RED: the new check in the browser audit failed on the old page with 3 cuts ("Committed", "2027-01-31", "2027-01-21"). GREEN after the fix (dates and masked accounts kept whole, cells break only a word that cannot fit). Whole gate without the live smoke: GATE: GREEN (118 unit and wording, 3 contract, 13 browser).

- 2026-12-22 20:30 UTC. look: unit parts. RED. `pytest -q tests/unit/test_look.py`: 13 failed, 4 passed, 3 errors in 1.61s

- 2026-12-22 20:30 UTC. look: browser parts. RED. `pytest -q tests/e2e/test_look.py`: 15 failed, 5 passed in 16.10s

- 2026-12-22 20:42 UTC. look: unit parts. GREEN. `pytest -q tests/unit/test_look.py`: 20 passed in 1.93s

- 2026-12-22 20:42 UTC. look: browser parts. GREEN. `pytest -q tests/e2e/test_look.py`: 20 passed in 13.23s

- 2026-12-22 20:47 UTC. look: catalog chip and arc width. RED. `pytest -q tests/unit/test_look.py tests/e2e/test_look.py`: 6 failed, 53 passed, 1 error in 20.87s

- 2026-12-22 20:49 UTC. look: catalog chip and arc width. GREEN. `pytest -q tests/unit/test_look.py tests/e2e/test_look.py`: 60 passed in 21.30s

- 2026-12-22 21:00 UTC. look: showcase mark filter, live crops. GREEN. `pytest -q tests/unit/test_look.py tests/e2e/test_look.py`: 61 passed in 17.25s

- 2026-12-22 21:03 UTC. look: diagram colours. RED. `pytest -q tests/unit/test_look.py`: 1 failed, 33 passed in 2.25s

- 2026-12-22 21:04 UTC. look: diagram colours. GREEN. `pytest -q tests/unit/test_look.py`: 34 passed in 7.37s

- 2026-12-22 21:34 UTC. whole suite on main (unit, wording, contract, browser). GREEN. `pytest -q tests/unit tests/test_wording.py tests/contract tests/e2e`: 196 passed in 37.80s

- 2026-12-23 00:13 UTC. stack named wentlive-a, parameters under /wentlive/, no crop for the name (tests/unit/test_demo_deploy.py). RED. `pytest -q tests/unit/test_demo_deploy.py`: 9 failed, 2 passed in 2.98s

- 2026-12-23 00:18 UTC. stack named wentlive-a, parameters under /wentlive/, no crop for the name (tests/unit/test_demo_deploy.py). GREEN. `pytest -q tests/unit/test_demo_deploy.py`: 11 passed in 1.49s

- 2026-12-23 00:17 UTC. Real deploy, second time. Stack wentlive-a (no "demo" in the name) deployed in us-east-2 in a customer account through the deploy role, watched (live), record written from the real stack, agent asked on a real Sandbox opportunity (1 message), AWS refused Launched (valid solution), stack deleted, then describe_stacks said: "Stack with id wentlive-a does not exist". The Sandbox record made for it was retired and closed. AWS calls counted by the tool: 39 (CloudFormation 11, partnercentral-selling 20, STS 7, S3 1); agent messages 1 of 3. Pictures: `live-real-1-board`, `live-real-2-card-agent-answer`, `live-real-3-card-aws-refusal`, each at 1440x900 and 390x844, whole, no crop for the name.
- 2026-12-23. Whole suite on the branch: python -m pytest tests --ignore=tests/contract: 196 passed.

- 2026-12-23 00:25 UTC. film: captions, shot list, story file, harness limits (tests/unit/test_film.py). RED. `pytest -q tests/unit/test_film.py`: 9 failed, 6 passed in 0.30s

- 2026-12-23 00:36 UTC. film: captions, shot list, story file, harness limits, one dry run shot (tests/unit/test_film.py, tests/e2e/test_film_harness.py; the e2e file was written after the harness, so it has no red run). GREEN. `pytest -q tests/unit/test_film.py tests/e2e/test_film_harness.py tests/test_wording.py`: 19 passed in 26.71s

- 2026-12-23 00:39 UTC. film: no other company in the film, outside check result in the story file (tests/unit/test_film.py). RED. `pytest -q tests/unit/test_film.py`: 1 failed, 16 passed in 0.19s

- 2026-12-23 00:39 UTC. outside check: 5 tier numbers against AWS pages (tests/unit/test_outside_check.py). RED. `pytest -q tests/unit/test_outside_check.py`: 6 failed in 0.19s

- 2026-12-23 00:41 UTC. film without another company's name, outside check read live (tests/unit/test_film.py, tests/unit/test_outside_check.py, tests/test_wording.py). GREEN. `pytest -q tests/unit/test_film.py tests/unit/test_outside_check.py tests/test_wording.py`: 25 passed in 0.16s

- 2026-12-23 00:43 UTC. film shot S2 split: S2 AWS tiers page for caption 3, S2b our board for captions 4 to 6 (tests/unit/test_film.py, tests/unit/test_outside_check.py, tests/test_wording.py; dry run of S2, S2b, S15 on the stand in). GREEN. `pytest -q tests/unit/test_film.py tests/unit/test_outside_check.py tests/test_wording.py`: 25 passed in 0.25s

- 2026-12-23 06:35 UTC. film revised for real and synthetic shots: worlds, refilm marks, caption rules (tests/unit/test_film.py, tests/unit/test_outside_check.py, tests/test_wording.py; the new caption test was shown to fail on a bad caption; dry run of all 17 shots). GREEN. `pytest -q tests/unit/test_film.py tests/unit/test_outside_check.py tests/test_wording.py`: 27 passed in 0.91s

- 2026-12-23 10:36 UTC. film standard: home made recorder removed; film tests kept (tests/unit/test_film.py, tests/unit/test_outside_check.py, tests/test_wording.py). GREEN. `pytest -q tests/unit/test_film.py tests/unit/test_outside_check.py tests/test_wording.py`: 23 passed in 0.20s

- 2026-12-23 11:07 UTC. honest note about the film in About and README (tests/unit/test_film_note.py). RED. `pytest -q tests/unit/test_film_note.py`: 4 failed in 2.03s

- 2026-12-23 11:19 UTC. honest note about the film in About and README (tests/unit/test_film_note.py, test_look.py, test_wording.py). GREEN. `pytest -q tests/unit/test_film_note.py tests/unit/test_look.py tests/test_wording.py`: 40 passed in 3.58s

- 2026-12-23 11:27 UTC. try-it page (tests/unit/test_try_it.py, tests/e2e/test_try_it.py): the tests were written beside the builder, so there is no earlier red run; the run below is the first. RED. `pytest -q tests/unit/test_try_it.py tests/e2e/test_try_it.py`: 2 failed, 24 passed, 18 errors in 5.48s

- 2026-12-23 11:30 UTC. try-it page and cover (tests/unit/test_try_it.py, tests/e2e/test_try_it.py, tests/unit/test_cover.py). GREEN. `pytest -q tests/unit/test_try_it.py tests/e2e/test_try_it.py tests/unit/test_cover.py`: 29 passed in 5.54s
