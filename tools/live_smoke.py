"""A short live run on the real Sandbox. At most 3 agent messages, 35 seconds apart. Never prints a key.

It makes one fictional opportunity, plays the AWS review, builds the record from a local stand in stack (there is no
real customer stack yet), asks the agent, and then lets a person's yes go to AWS. If AWS refuses, the refusal is
printed in plain words. That is the right result today: the Sandbox has no valid solution yet.
Usage: python tools/live_smoke.py"""
import sys
import tempfile
import time
import uuid
from pathlib import Path

from pckit import aws, config, selling
from pckit.approvals import ApprovalStore
from pckit.mcp_client import McpClient
from pckit.redact import mask_text

from went_live import agent_steps, apply as apply_mod, demo, evidence, intake, runtime
from went_live.db import Db
from went_live.services import Services

MESSAGE_CAP = 3
EXAMPLE_ACCOUNT = "123456789012"   # the example number from the AWS documentation, not a real account


class CountingAgent:
    def __init__(self, inner):
        self.inner, self.sent = inner, 0

    def send_message(self, *args, **kwargs):
        if self.sent >= MESSAGE_CAP:
            raise RuntimeError(f"The smoke run stops at {MESSAGE_CAP} agent messages.")
        self.sent += 1
        return self.inner.send_message(*args, **kwargs)


def main() -> int:
    made: list[str] = []
    settings_holder: dict = {}
    try:
        return run(made, settings_holder)
    finally:
        if made:
            from went_live import retire
            for r in retire.retire(settings_holder["settings"], made, wait=lambda: time.sleep(1)):
                print("Retired", r["id"], "closed:", r["closed"], r.get("error") or r.get("skipped") or "")


def run(made: list, holder: dict) -> int:
    key = runtime.key_file()
    if key is None or not key.exists():
        print("No key file. The live smoke is skipped. Set PCKIT_KEY_FILE to the path of a Sandbox key file to run it.")
        return 0
    data = Path(tempfile.mkdtemp())
    settings = config.Settings(key_file=key, profile=None, data_dir=data, source_product="Went Live")
    holder["settings"] = settings
    agent = CountingAgent(McpClient(settings))
    cfn = demo.DemoCloudFormation()
    svc = Services(settings=settings, db=Db(data), store=ApprovalStore(data), mcp=agent, cfn=cfn)

    company = "Smoke Test Orchard (fictional)"
    body = demo._body(company, "Prospect", "1200.00", ("Sam", "Rivera"))
    body["PartnerOpportunityIdentifier"] = "wl-smoke-" + uuid.uuid4().hex[:8]
    oid = selling.create_opportunity(settings, body)["Id"]
    made.append(oid)
    selling.submit_co_sell(settings, oid)
    selling.play_aws_review(settings, oid, "Approved")
    print("Made the fictional opportunity", oid, "and played the AWS review: Approved.")

    from pckit import clock
    cfn.add("wentlive-smoke", "CREATE_COMPLETE", clock.utcnow())
    launch_id = intake.notify(svc.db, oid, EXAMPLE_ACCOUNT, "wentlive-smoke", "us-east-2", "smoke-run")
    intake.watch_stack(settings, svc.db, launch_id, "stand-in", cfn=cfn, sleep=lambda s: None)
    evidence.build(settings, svc.db, launch_id, "stand-in", company, cfn=cfn)
    print("Built the record from a local stand in stack. There is no real customer stack in this run.")

    proposal = agent_steps.propose(svc, launch_id)
    print(f"Agent answered: {proposal.kind}.")
    print(mask_text(proposal.text)[:600])
    for d in proposal.differences:
        print(f"Difference at {d.path}: plan {d.plan_value!r}, agent {d.agent_value!r}")
    for b in proposal.plan.blockers:
        print(f"Still needed: {b.path}: {b.text}")
    if svc.db.get(launch_id)["state"] == "awaiting_approval":
        result = apply_mod.apply(svc, launch_id, "approve", "Smoke Run")
        print(f"After the yes: {result.state}. {mask_text(result.detail)}")
        for item in result.items:
            print(f"  AWS named {item.field}: {item.text}")
        if result.state == "launched" and agent.sent + 2 <= MESSAGE_CAP:
            apply_mod.followups(svc, launch_id)
        elif result.state == "launched":
            print("Follow up questions skipped to stay within the message cap.")
    print(f"Agent messages sent: {agent.sent} of {MESSAGE_CAP}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
