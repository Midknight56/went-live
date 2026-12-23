# Went Live: state

Updated 22 Dec 2026.

## Built

- The launch table and deploy intake (`notify`, `watch_stack`).
- The evidence record (raw JSON with a SHA-256, and a short text).
- The Launched plan from the requirements file, and plain words for any AWS refusal.
- The agent proposal, the decision step (approve, reject, override), the read back, the receipt and two follow up questions.
- The tier meter.
- The pages (board, card, receipt) in the launch board look: night navy, launch green, the arc tier meter and three lanes. One theme in `app.css`, local fonts. The `wentlive` commands.
- Demo files: the customer stack, the roles text, the deploy script and its helper. Integrations for a pipeline.
- Demo data for the pages, with a showcase switch (`wentlive serve --demo --showcase`).

## Tested

See `docs/TEST-LOG.md`. Unit, contract (stand in and real Sandbox) and browser tests are green. A short live run on the Sandbox ends in AWS's own refusal, shown in plain words.

## Waiting on something outside this repo

- The Sandbox has no valid solution yet, so a deal cannot reach Launched there. The same code will finish with no change once a valid solution exists.
- The deploy role exists and the real deploy has been run twice (22 Dec 2026): stack `wentlive-a` in us-east-2, watched, proof written, deleted after, deletion read back. Tests still use botocore's Stubber, never live calls.
- The meaning of "locked after approval" is read from refusals. The list may be longer.

## Owed

- The film. Captions, shot list, story file and harness are ready (`docs/film/`, decision 40). Shots S11 to S16 wait for the real Launched write.
- A pass of the whole gate on the last commit (see the test log).
