"""Records for tests. Every name is made up and ends with (fictional). Emails use example.com."""
import copy

from pckit import clock
from pckit.fake import FakePartnerCentral

from tests.conftest import CUSTOMER_ACCOUNT


def body(company="Harbour Loom Foods (fictional)", stage="Committed", spend="2500.00", use_case="Containers & Serverless",
         state="Washington", sales=True, account=None, currency="USD", frequency="Monthly", contacts=True):
    address = {"CountryCode": "US"}
    if state:
        address["StateOrRegion"] = state
    customer = {"Account": {"CompanyName": company, "WebsiteUrl": "https://example.com/harbour",
                            "Industry": "Retail", "Address": address}}
    if account:
        customer["Account"]["AwsAccountId"] = account
    if contacts:
        customer["Contacts"] = [{"FirstName": "Maya", "LastName": "Okafor", "Email": "maya@example.com",
                                 "BusinessTitle": "Head of Platform"}]
    project = {"Title": "Move the order system to AWS", "CustomerBusinessProblem":
               "The order system runs in one old data room and fails each quarter end. The budget owner wants it on AWS.",
               "DeliveryModels": ["SaaS or PaaS"],
               "ExpectedCustomerSpend": [{"Amount": spend, "CurrencyCode": currency, "Frequency": frequency,
                                          "TargetCompany": "AWS"}]}
    if use_case:
        project["CustomerUseCase"] = use_case
    if sales:
        project["SalesActivities"] = ["Conducted POC / Demo"]
    return {"Origin": "Partner Referral", "OpportunityType": "Net New Business",
            "PrimaryNeedsFromAws": ["Co-Sell - Technical Consultation"], "PartnerOpportunityIdentifier": "wl:test",
            "Customer": customer, "Project": project,
            "LifeCycle": {"Stage": stage, "TargetCloseDate": "2027-01-31", "NextSteps": "Wait for go live."}}


def add(fake: FakePartnerCentral, approved=True, solution=True, **kw) -> str:
    """Make an opportunity in the fake. By default AWS approved it and it has a valid solution."""
    client = fake.client("partnercentral-selling")
    data = body(**kw)
    data["PartnerOpportunityIdentifier"] = f"wl:test-{len(fake.opportunities)}"   # the service wants a unique value
    made = client.create_opportunity(Catalog="Sandbox", ClientToken=str(len(fake.opportunities)) + "-token", **data)
    oid = made["Id"]
    if approved:
        fake.touch(oid, {"LifeCycle": {"ReviewStatus": "Approved"}})
    if solution:
        fake.add_solution("S-1000001")
        fake.opportunities[oid]["RelatedEntityIdentifiers"]["Solutions"].append("S-1000001")
    return oid


def launch_row(opportunity_id, live_utc="2026-12-22T11:00:00+00:00", account=CUSTOMER_ACCOUNT, **extra):
    row = {"id": "wl-test000001", "opportunity_id": opportunity_id, "customer_account": account,
           "live_utc": live_utc, "stack_id": "wentlive-demo-a", "region": "us-east-2", "run_id": "run-42"}
    row.update(extra)
    return row


# ---- a scripted agent that can also write to the fake, like the real one does after an approve
import json

from pckit import approvals as approvals_mod
from pckit.agent_reply import AgentTurn, parse_turn
from pckit.fake import FakeAgent

SESSION = "session-001eea43-1b0f-4883-b39f-00c9a327ccff"


def approval_turn(payload: dict, tool_use_id="tooluse_1", session=SESSION):
    request = {"tool_use_id": tool_use_id, "tool_name": "update_opportunity_enhanced", "input": {"payload": payload},
               "tool_description": "Tool: update_opportunity_enhanced"}
    return FakeAgent._wrap({"role": "assistant", "status": "requires_approval", "sessionId": session,
                            "content": [{"type": "tool_approval_request", "content": {"text": json.dumps(request)}}]})


def text_turn(text, session=SESSION):
    return FakeAgent.complete_result(text, session)


class ScriptedAgent:
    """Plays turns in order. On an `approve` block it applies the last approval request's payload to the fake."""

    def __init__(self, fake, turns):
        self.fake, self.turns, self.calls, self.last_payload = fake, list(turns), [], None

    def send_message(self, content, session_id=None, catalog=None, on_event=None) -> AgentTurn:
        self.calls.append({"content": content, "session_id": session_id, "catalog": catalog})
        assert self.turns, "The scripted agent has no more turns."
        for block in content:
            if block.get("type") == "tool_approval_response" and block["decision"] == "approve" and self.last_payload:
                payload = self.last_payload
                oid = payload["Identifier"]
                self.fake.touch(oid, {k: v for k, v in payload.items() if k not in ("Identifier",)})
        result = self.turns.pop(0)
        turn = parse_turn(result)
        if turn.approvals:
            self.last_payload = turn.approvals[0].parameters.get("payload")
        return turn
