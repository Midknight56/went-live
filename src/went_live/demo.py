"""Demo data: a small made up world to show the app. Every company here is fictional.

It runs the same code as the real Sandbox. Only the clients differ: an in memory Partner Central, a CloudFormation
answer written here, and an agent that plays a fixed script."""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pckit import clock
from pckit.agent_reply import AgentTurn, parse_turn
from pckit.approvals import ApprovalStore
from pckit.config import Settings
from pckit.fake import FakeAgent, FakePartnerCentral

from . import requirements
from .db import Db
from .services import Services

SESSION = "session-0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0"
SOLUTION = "S-1000001"


class DemoCloudFormation:
    """Answers the three CloudFormation reads the app makes."""

    def __init__(self):
        self.stacks: dict[str, dict] = {}

    def add(self, name: str, status: str, when: datetime, reason: str | None = None) -> str:
        stack_id = f"arn:aws:cloudformation:us-east-2:123456789012:stack/{name}/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        stack = {"StackId": stack_id, "StackName": name, "CreationTime": when, "StackStatus": status,
                 "Parameters": [{"ParameterKey": "ReleaseVersion", "ParameterValue": "1.0.0"}]}
        if reason:
            stack["StackStatusReason"] = reason
        self.stacks[name] = stack
        return name

    def describe_stacks(self, StackName):
        return {"Stacks": [self.stacks[StackName]]}

    def describe_stack_events(self, StackName):
        stack = self.stacks[StackName]
        return {"StackEvents": [{"StackId": stack["StackId"], "EventId": "e1", "StackName": StackName,
                                 "Timestamp": stack["CreationTime"], "ResourceStatus": stack["StackStatus"],
                                 "ResourceType": "AWS::CloudFormation::Stack"}]}

    def describe_stack_resources(self, StackName):
        return {"StackResources": [{"StackName": StackName, "LogicalResourceId": "ReleaseMarker",
                                    "ResourceType": "AWS::SSM::Parameter", "Timestamp": self.stacks[StackName]["CreationTime"],
                                    "ResourceStatus": "CREATE_COMPLETE"}]}


class DemoAgent:
    """Plays the agent for the demo. It proposes exactly the changes the plan holds, and writes them after a yes."""

    def __init__(self, fake: FakePartnerCentral, db: Db):
        self.fake, self.db, self.calls, self._payloads = fake, db, [], {}

    def _launch_for(self, oid: str) -> dict:
        return next(r for r in self.db.list() if r["opportunity_id"] == oid)

    def send_message(self, content, session_id=None, catalog=None, on_event=None) -> AgentTurn:
        self.calls.append({"content": content, "session_id": session_id})
        session = session_id or SESSION
        first = content[0]
        if first.get("type") == "tool_approval_response":
            payload = self._payloads.get(first["toolUseId"])
            if first["decision"] == "approve" and payload:
                oid = payload["Identifier"]
                self.fake.touch(oid, {k: v for k, v in payload.items() if k != "Identifier"})
                text = "Done. The opportunity is now Launched."
            elif first["decision"] == "reject":
                text = "Understood. I changed nothing. What should I say instead?"
            else:
                text = "I will plan this again."
            return parse_turn(FakeAgent.complete_result(text, session))
        text = first.get("text", "")
        found = re.search(r"opportunity (O[0-9]+)", text)
        if text.startswith("Please progress") and found:
            oid = found.group(1)
            launch = self._launch_for(oid)
            plan = requirements.plan(self.fake.opportunities[oid], launch)
            payload = {"Identifier": oid, **requirements.as_update(plan)}
            tool_use_id = "tooluse_" + launch["id"]
            self._payloads[tool_use_id] = payload
            request = {"tool_use_id": tool_use_id, "tool_name": "update_opportunity_enhanced",
                       "input": {"payload": payload}, "tool_description": "Tool: update_opportunity_enhanced"}
            return parse_turn(FakeAgent._wrap({"role": "assistant", "status": "requires_approval", "sessionId": session,
                                               "content": [{"type": "ASSISTANT_RESPONSE", "content": {"text":
                                                   "The stack is live and the account matches. I can move this to Launched."}},
                                                           {"type": "tool_approval_request", "content": {"text": json.dumps(request)}}]}))
        if "funding" in text:
            reply = "I found no funding programme for this stage. I could not check programmes that need a Marketplace listing."
        elif "next steps" in text:
            reply = "Check in with the customer after 30 days and ask how the first month went."
        else:
            reply = "I have no changes to make."
        return parse_turn(FakeAgent.complete_result(reply, session))


TEAM_MEMBER = {"FirstName": "Rowan", "LastName": "Ashgrove (fictional)", "Email": "rowan@example.com",
               "BusinessTitle": "OpportunityOwner"}


def _body(company: str, stage: str, spend: str, contact: tuple[str, str], **extra) -> dict:
    return {"Origin": "Partner Referral", "OpportunityType": "Net New Business",
            "PrimaryNeedsFromAws": ["Co-Sell - Technical Consultation"], "PartnerOpportunityIdentifier": f"demo:{company[:20]}",
            "Customer": {"Account": {"CompanyName": company, "WebsiteUrl": "https://example.com/" + company.split()[0].lower(),
                                     "Industry": "Retail", "Address": {"CountryCode": "US", "StateOrRegion": "Washington"}},
                         "Contacts": [{"FirstName": contact[0], "LastName": contact[1], "Email": "contact@example.com",
                                       "BusinessTitle": "Head of Platform"}]},
            "Project": {"Title": f"Move {company.split()[0]} systems to AWS",
                        "CustomerBusinessProblem": "The current setup fails each quarter end. The budget owner wants it on AWS this year.",
                        "DeliveryModels": ["SaaS or PaaS"], "CustomerUseCase": "Containers & Serverless",
                        "SalesActivities": ["Conducted POC / Demo"],
                        "ExpectedCustomerSpend": [{"Amount": spend, "CurrencyCode": "USD", "Frequency": "Monthly", "TargetCompany": "AWS"}]},
            "LifeCycle": {"Stage": stage, "TargetCloseDate": "2027-01-31", "NextSteps": "Wait for go live."},
            "OpportunityTeam": [dict(TEAM_MEMBER)], **extra}


def add_deal(services: Services, company: str, stage: str = "Committed", approved: bool = True, spend: str = "2500.00",
             contact: tuple[str, str] = ("Maya", "Okafor"), closed: str | None = None) -> str:
    """A fictional opportunity in the demo Partner Central. Returns its id."""
    fake = services.selling_client.pc
    made = services.selling_client.create_opportunity(Catalog="Sandbox", ClientToken=company, **_body(company, stage, spend, contact))
    oid = made["Id"]
    fake.opportunities[oid]["RelatedEntityIdentifiers"]["Solutions"].append(SOLUTION)
    fake.opportunities[oid]["OpportunityTeam"] = [dict(TEAM_MEMBER)]   # the stand in makes its own owner; use the invented one
    if approved:
        fake.touch(oid, {"LifeCycle": {"ReviewStatus": "Approved"}})
    if closed:
        fake.touch(oid, {"LifeCycle": {"TargetCloseDate": closed}})
    return oid


def build(settings: Settings, session_gap: float = 1.0, showcase: bool = False) -> Services:
    """A fresh demo world in `settings.data_dir`.

    With `showcase` the same customers show without the "(fictional)" mark, the invented owner has no mark, and the
    stack names read wentlive-a to wentlive-d. The About page says the names are invented."""
    now = clock.utcnow()
    mark = "" if showcase else " (fictional)"
    owner = dict(TEAM_MEMBER, LastName="Ashgrove") if showcase else dict(TEAM_MEMBER)
    stack_name = (lambda letter: f"wentlive-{letter}") if showcase else (lambda letter: f"wentlive-demo-{letter}")
    fake = FakePartnerCentral(clock=clock.utcnow, account="111122223333")
    fake.add_solution(SOLUTION)
    selling = fake.client("partnercentral-selling")
    cfn = DemoCloudFormation()
    db = Db(settings.data_dir)

    def make(company, stage="Committed", approved=True, spend="2500.00", contact=("Maya", "Okafor"), closed=None):
        made = selling.create_opportunity(Catalog="Sandbox", ClientToken=company, **_body(company, stage, spend, contact))
        oid = made["Id"]
        fake.opportunities[oid]["RelatedEntityIdentifiers"]["Solutions"].append(SOLUTION)
        fake.opportunities[oid]["OpportunityTeam"] = [dict(owner)]
        if approved:
            fake.touch(oid, {"LifeCycle": {"ReviewStatus": "Approved"}})
        if closed:
            fake.touch(oid, {"LifeCycle": {"TargetCloseDate": closed}})
        return oid

    def launch(oid, account, stack, status, state, minutes_ago=30, reason=None, run="run-" + "1"):
        when = now - timedelta(minutes=minutes_ago)
        cfn.add(stack, status, when, reason)
        lid = db.insert(oid, account, "pipeline", stack, "us-east-2", run)
        db.update(lid, live_utc=when.isoformat() if status.endswith("_COMPLETE") and "ROLLBACK" not in status else None, state=state)
        return lid

    # already launched earlier this year: they fill the meter
    for index, (company, spend) in enumerate(((f"Cedar Quay Logistics{mark}", "900.00"),
                                              (f"Stonebridge Dental Group{mark}", "650.00"))):
        make(company, stage="Launched", spend=spend, closed=(now - timedelta(days=40 + index * 30)).date().isoformat())
    # today's board
    a = make(f"Harbour Loom Foods{mark}")
    b = make(f"Northgate Freight{mark}", contact=("Tomas", "Lindqvist"))
    c = make(f"Brightwater Clinics{mark}", approved=False, contact=("Aisha", "Rahman"))
    d = make(f"Pinecrest Outfitters{mark}")
    launch(a, "123456789012", stack_name("a"), "CREATE_COMPLETE", "noticed")
    launch(b, "210987654321", stack_name("b"), "UPDATE_COMPLETE", "noticed", minutes_ago=300)
    launch(c, "135792468013", stack_name("c"), "CREATE_COMPLETE", "noticed", minutes_ago=90)
    launch(d, "246801357902", stack_name("d"), "ROLLBACK_COMPLETE", "noticed", minutes_ago=15,
           reason="The ReleaseMarker resource failed to create.")
    services = Services(settings=settings, db=db, store=ApprovalStore(settings.data_dir), mcp=DemoAgent(fake, db),
                        selling_client=selling, s3_client=fake.client("s3"), account="111122223333", cfn=cfn,
                        followup_gap=session_gap, demo=True, showcase=showcase)
    # put each launch in the state its stack says
    from . import evidence, intake
    for row in db.list():
        if row["live_utc"]:
            name = cfn.stacks[row["stack_id"]]["StackName"]
            company = ((fake.opportunities[row["opportunity_id"]]["Customer"]["Account"]) or {}).get("CompanyName")
            evidence.build(settings, db, row["id"], "demo", company, cfn=cfn)
        else:
            stack = cfn.stacks[row["stack_id"]]
            db.update(row["id"], state="not_live", note=f"The stack ended as {stack['StackStatus']}. {stack.get('StackStatusReason', '')}".strip())
    return services
