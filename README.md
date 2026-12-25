OpsGuru is an AWS Premier Tier Partner. AWS's own case study says its sales team depended on manual entry, so "sales representatives avoided entering opportunities into ACE unless funding was required." Updates were rare, "leaving thousands of outdated records and an inaccurate pipeline that jeopardized funding and credibility." The company told AWS why that costs money: "Our funding and goals depend on ACE numbers." Combing through 3,000 line-item reports was part of the job. After the team automated the sync, AWS reports that it saved 2,400 hours a year. Source: [AWS Partner Success story, OpsGuru](https://aws.amazon.com/partners/success/opsguru-fours-case-study/).

# Went Live

Went Live is for the person at an AWS partner who owns the co-sell pipeline in AWS Partner Central. Their customer has gone live on AWS, but the deal still sits open in Partner Central, because moving it to Launched takes a close date, the customer's AWS account, a valid solution and more.

When a customer's stack goes live, Went Live watches it, writes a short proof, asks the AWS Partner Central agent to progress the deal, and shows one card. A person reads the card and says yes. Went Live then writes the change and reads the deal back before it shows a success.

It fits Track 2, Co-sell Acceleration: "Automate your co-sell pipeline to improve pipeline hygiene and quality, speed up deals, or bring more of your sales team into co-sell." It uses the AWS Partner Central agent through the AWS Partner Central MCP server, the AWS Partner Central Selling API, AWS CloudFormation and AWS STS. It only uses the `Sandbox` catalog.

## Judging criteria at a glance

**Technological Implementation.** How thoroughly and skillfully does the project use AWS Partner Central agents through the AWS Partner Central MCP Server, the AWS Partner Central APIs, or both? Does the project reflect genuine effort and a working, non-trivial implementation?

Went Live uses both. It talks to the agent through the MCP server in [agent_steps.py](https://github.com/Midknight56/went-live/blob/main/src/went_live/agent_steps.py) and [apply.py](https://github.com/Midknight56/went-live/blob/main/src/went_live/apply.py). It reads and writes the opportunity through the Selling API. It reads the customer's stack with a role it assumes in [roles.py](https://github.com/Midknight56/went-live/blob/main/src/went_live/roles.py) and [intake.py](https://github.com/Midknight56/went-live/blob/main/src/went_live/intake.py). The proof record has a SHA-256 hash and drops parameter values and resource properties ([evidence.py](https://github.com/Midknight56/went-live/blob/main/src/went_live/evidence.py)). AWS's refusals are turned into plain words and into new needs ([requirements.py](https://github.com/Midknight56/went-live/blob/main/src/went_live/requirements.py)). In a fresh clone of this repository, 243 unit and wording tests, 3 contract tests on the in memory copy and 75 browser tests passed on 25 Dec 2026. The 3 contract tests run on the real Sandbox only when a key file is set and `PCKIT_CONTRACT_LIVE=yes` ([test_launched_contract.py](https://github.com/Midknight56/went-live/blob/main/tests/contract/test_launched_contract.py)).

**Design.** Does the project deliver a complete, coherent product experience, not just a technical proof of concept?

There are three pages: the launch board, the card and the receipt, plus an About page. The pages have an empty board, a message while the agent works, and an error page. The card shows the proof, each field before and after, what AWS also needs, and the agent's words under the label "Written by the AWS agent. Check it." The receipt carries a LAUNCHED stamp. A browser test measures padding, edge distance, gaps and cut text at 1366, 1920 and 390 pixels wide, and 44 px touch targets at 390 pixels wide ([test_pages.py](https://github.com/Midknight56/went-live/blob/main/tests/e2e/test_pages.py)). The pages are in [templates](https://github.com/Midknight56/went-live/tree/main/src/went_live/web/templates).

**Potential Impact.** Does the project make a credible, specific case for solving a real problem for a real audience, and does the solution actually address that problem based on what's demonstrated?

AWS's Services Partner Tiers page lists 3 launched opportunities for Select, 20 for Advanced and 50 for Premier. ISV Accelerate asks for a minimum of 5 launched opportunities and 15 qualified opportunities in the past 12 months. These pages count launched opportunities, so a deal left open is not one of them. Went Live shows a tier meter from your own launched deals ([tiers.py](https://github.com/Midknight56/went-live/blob/main/src/went_live/tiers.py), numbers and source in [tiers.yaml](https://github.com/Midknight56/went-live/blob/main/src/went_live/tiers.yaml)). AWS decides tiers. The meter only counts. Real deploys were run in our own AWS account, which stood in for the customer, up to the agent's answer on a real Sandbox deal. The last write is blocked today: the Sandbox has no valid solution, and AWS refuses the update with its own words, which the card shows.

**Innovation/Idea.** How creative and novel is the concept and does the project differ from existing concepts?

The trigger is the customer's own stack, not a person remembering. The deal moves only after one named person says yes: [apply.py](https://github.com/Midknight56/went-live/blob/main/src/went_live/apply.py) refuses an empty name, and it is the only code that writes the Launched update. One other function, retire.py, closes the test records that Went Live itself made, without a name, and touches no other record (the live smoke run and the picture tool call it; the pages and the commands do not). The agent's text is masked for account numbers, escaped, and shown with a label ([card.py](https://github.com/Midknight56/went-live/blob/main/src/went_live/card.py), [richtext.py](https://github.com/Midknight56/went-live/blob/main/src/went_live/richtext.py)). After launch it asks the agent two short questions, funding and next steps, and never approves a write the agent asks for.

**Presentation.** Does the video clearly demonstrate the project working end-to-end? Does the pitch communicate what problem is solved, who it's for, and why it matters? Is the overall presentation easy to follow?

Two diagrams show the systems and the one approval point: [architecture](https://github.com/Midknight56/went-live/blob/main/docs/pictures/architecture.png) and [flow](https://github.com/Midknight56/went-live/blob/main/docs/pictures/flow.png). The flow has four zones: when the stack goes live, before the yes, after the yes and after the launch. Before the yes, Went Live changes no Partner Central record: it reads the deal, uploads the proof file to our own S3 bucket and sends the agent one message that says not to change anything. The Launched update is written only after the yes. The film is linked at the top. Built from 21 to 25 December 2026.

Film (2:49): https://www.youtube.com/watch?v=_iN9BoJyzUo

Try it in the browser, no login, nothing to install: https://went-live-walk.pages.dev/

## What runs on real data in the film

The film mixes two kinds of data. These steps run on real data, from 43.8 s to 106.4 s: the stack `wentlive-a` in our own AWS account (made for the film and deleted after), the proof Went Live writes from that stack, the question to the AWS Partner Central agent and its answer, and AWS's own words about what is still missing. The tier numbers on AWS's page were read from that page on the day of the take, and 5 of 5 matched.

The film also shows AWS's own pages, read live and read only (the Services Partner Tiers page, the ISV Accelerate page and one partner story, with every other company's name covered), and a terminal with two real commands, `wentlive notify` and `wentlive status`, and their real answers (they use only the local record, so no AWS call is made). The clock in the top bar of the pages runs on the film's own time.

These steps run on synthetic data, in a copy of the Partner Central side that runs in memory: the board with its deals, the one yes, the write and the read back, the receipt with the LAUNCHED stamp, the meter counting a launched deal, and the closing board. The customer names there are invented. The reason is AWS's own answer. The Sandbox lists 0 solutions to attach to a deal (a read of the solution list returned an empty list on 23 Dec 2026), and AWS refuses the Launched stage with these words: "Specify a valid solution before moving the opportunity to "Committed" or "Launched" stage. "Other" is not an acceptable value as a solution offered once a deal has progressed beyond Business Validation." You can see the same refusal yourself: run `wentlive propose` and then `wentlive approve` on a Sandbox deal. If AWS opens the Sandbox, the Launched steps are filmed again on real data.

## Try it

The fastest way: open https://went-live-walk.pages.dev/. It is a recorded walk through of seven pages saved from the app, with no login and no AWS account. The walk keeps to one deal from the board to the receipt: step 1 the board, step 2 the card, step 3 your decision (type a name and press Approve), step 4 the receipt, step 5 the board after. Step 6 shows, as text, one real answer from AWS's agent, from our run on 23 Dec 2026 (UTC), about another deal, and says so on the page. Step 7 is about the walk. The customer names in steps 1 to 5 are invented.

To run the app yourself you need Python 3.12 and Git, and an internet connection for the install (the client kit comes from its public repository, Apache 2.0). The commands below are for Windows (PowerShell). On macOS and Linux the command `python` may be `python3`, and you write `.venv/bin/python` where it says `.venv\Scripts\python`, and `.venv/bin/wentlive` where it says `.venv\Scripts\wentlive`.

```
git clone https://github.com/Midknight56/went-live
cd went-live
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\wentlive serve --demo --showcase --port 8767
```

Open `http://127.0.0.1:8767`. The pages show invented launches on an in memory copy of the Partner Central side. Under Proof ready, open the card of Harbour Loom Foods, press Ask the AWS agent, read the proof, press Approve with a name, and open the receipt. The pages answer only on `127.0.0.1` and `localhost`.

To read the real Partner Central Sandbox, leave out `--demo` and set the environment variable `PCKIT_KEY_FILE` to the path of a Sandbox key file. The key file is read from that variable and from nowhere else. Without it, the command stops and says so.

## How it works

1. Your pipeline finishes a deploy and tells Went Live (`wentlive notify`): the opportunity id, the customer's AWS account, the stack and the region. The scripts in `integrations/` run the next two steps for you.
2. `wentlive watch-stack` watches the customer's CloudFormation stack until CloudFormation reports an end status. CREATE_COMPLETE or UPDATE_COMPLETE counts as live. Any other end, or 30 minutes with no end, puts the deal under Not live. Then `wentlive evidence` writes a short record of it.
3. It asks the Partner Central agent to progress the deal to Launched. The agent's answer is shown on the card, labelled as written by the AWS agent.
4. A person reads the card. It shows the proof, each field before and after, and anything AWS also needs.
5. One yes writes the change. Went Live then reads the opportunity back. If it does not read Launched with the right close date and account, the card says so. It never shows a success it did not read back.
6. After launch it asks the agent two short questions (funding, next steps) and puts the answers on the receipt.

No deal moves to Launched without a named person's yes. Only the `Sandbox` catalog is used.

## Commands

| Command | What it does |
| --- | --- |
| `wentlive notify --opportunity O123 --account 123456789012 --stack NAME --region us-east-2 --run-id ID` | Record that a deploy happened. Prints the launch id. |
| `wentlive watch-stack LAUNCH_ID` | Wait until the stack is live or failed. |
| `wentlive evidence LAUNCH_ID` | Write the record of the go live. |
| `wentlive propose LAUNCH_ID` | Ask the agent to progress the deal. Changes nothing. |
| `wentlive approve LAUNCH_ID --by NAME` | Write the change after your yes. Also `reject LAUNCH_ID --by NAME` and `override LAUNCH_ID --by NAME --message TEXT`. |
| `wentlive meter` | Count launched deals toward the next AWS tier. |
| `wentlive status` | List the launches. |
| `wentlive serve --port 8767` | Open the pages. Add `--demo` to use made up data. |

## Pages

- `/` the launch board by state, and the tier meter.
- `/launch/{id}` the card: proof, before and after for each field, the agent's words, Approve, Reject and Edit.
- `/receipt/{id}` the receipt with the LAUNCHED stamp.
- `/about` what the data on the pages is.

The tier meter counts launched deals from your own records. The numbers and their source are in `src/went_live/tiers.yaml`. AWS decides tiers.

## Demo

`demo/customer-stack.yaml` is a stack with one standard parameter. `demo/roles.md` holds the two roles it needs and `demo/deploy.ps1` deploys it and tells Went Live (it is a PowerShell script: `pwsh` on macOS and Linux). `integrations/post-deploy.sh` is the same message for a shell.

## What is blocked today

The last step, Launched, cannot finish on the Sandbox yet. The Sandbox lists 0 solutions (read on 23 Dec 2026), a deal needs a valid solution for that stage, and AWS refuses the update. The code path is tested on a stand in and was run live up to AWS's refusal. We have not proved that the same code would finish once a valid solution exists. The agent itself warned, on a real Sandbox deal, that moving a deal straight from Prospect to Launched may still be refused, because AWS checks the order of stages on its side, and a person must still supply the customer use case, the sales activities and the state or region.

## Tests

```
.venv\Scripts\python -m playwright install chromium
.venv\Scripts\python tools\gate.py
```

On macOS and Linux: `.venv/bin/python -m playwright install chromium` and `.venv/bin/python tools/gate.py`. The browser tests need the Chromium that the first command installs, and they are skipped when less than 8 GB of memory is free. The gate runs lint, unit and wording tests, contract tests on an in memory stand in, browser tests (headless), and a short live run on the Sandbox when `PCKIT_KEY_FILE` points to a key file (`--no-live` leaves that out).

## Licence

Apache 2.0.
