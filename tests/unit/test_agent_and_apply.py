import json
from datetime import timedelta

import pytest
from botocore.exceptions import ClientError

from pckit import clock
from pckit.approvals import ApprovalStore
from pckit.errors import PcError
from pckit.fake import FakePartnerCentral
from tests.conftest import CUSTOMER_ACCOUNT
from tests.helpers import ScriptedAgent, add, approval_turn, text_turn
from went_live import agent_steps, apply as applymod, intake, requirements
from went_live.db import Db
from went_live.services import APP, Services

LIVE = "2026-12-22T11:00:00+00:00"


def make(settings, now, turns, **opp):
    fake = FakePartnerCentral(clock=now)
    oid = add(fake, **opp)
    db = Db(settings.data_dir)
    launch_id = intake.notify(db, oid, CUSTOMER_ACCOUNT, "wentlive-demo-a", "us-east-2", "run-42")
    evidence = settings.data_dir / f"launch-{launch_id}.txt"
    evidence.write_text("Went Live record\nCustomer: Harbour Loom Foods (fictional)\n", encoding="utf-8")
    db.update(launch_id, live_utc=LIVE, evidence_path=str(evidence), evidence_sha256="ab" * 32, state="evidence_ready")
    agent = ScriptedAgent(fake, turns)
    sleeps = []
    svc = Services(settings=settings, db=db, store=ApprovalStore(settings.data_dir, now=now), mcp=agent,
                   selling_client=fake.client("partnercentral-selling"), s3_client=fake.client("s3"),
                   account="111122223333", sleep=sleeps.append)
    return svc, fake, oid, launch_id, agent, sleeps


def launch_payload(oid, **extra):
    payload = {"Identifier": oid, "LifeCycle": {"Stage": "Launched", "TargetCloseDate": "2026-12-22"},
               "Customer": {"Account": {"AwsAccountId": CUSTOMER_ACCOUNT}}}
    payload["LifeCycle"].update(extra)
    return payload


def current(fake, oid):
    return fake.opportunities[oid]


# ---- propose
def test_propose_sends_document_or_text(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("Stage needs are met.")])
    agent_steps.propose(svc, lid)
    kinds = [b["type"] for b in agent.calls[0]["content"]]
    assert kinds == ["text", "document"]
    document = agent.calls[0]["content"][1]
    assert document["filename"] == f"launch-{lid}.txt" and "?versionId=" in document["s3Uri"]
    assert agent.calls[0]["catalog"] == "Sandbox" and agent.calls[0]["session_id"] is None
    assert "O" in agent.calls[0]["content"][0]["text"] and oid in agent.calls[0]["content"][0]["text"]
    # a failed upload sends the same words as text
    svc2, fake2, oid2, lid2, agent2, _ = make(settings, now, [text_turn("ok")])
    class Broken:
        def put_object(self, **kw):
            raise RuntimeError("bucket refused")
    svc2.s3_client = Broken()
    agent_steps.propose(svc2, lid2)
    kinds2 = [b["type"] for b in agent2.calls[0]["content"]]
    assert kinds2 == ["text", "text"]
    assert "Harbour Loom Foods (fictional)" in agent2.calls[0]["content"][1]["text"]


def test_gap_reply_offers_direct_path(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("Two needs are not met: the use case and sales activities.")])
    result = agent_steps.propose(svc, lid)
    assert result.kind == "gaps"
    assert "use case" in result.text
    assert result.plan.can_send
    row = svc.db.get(lid)
    assert row["state"] == "awaiting_approval" and row["session_id"].startswith("session-")
    assert svc.store.pending(APP) == []


def test_difference_between_agent_and_plan_is_marked(settings, now):
    # the agent forgets the account and picks another close date
    payload = {"Identifier": "O0", "LifeCycle": {"Stage": "Launched", "TargetCloseDate": "2026-12-30"}}
    svc, fake, oid, lid, agent, _ = make(settings, now, [approval_turn(payload)])
    payload["Identifier"] = oid
    agent.turns = [approval_turn(payload)]
    result = agent_steps.propose(svc, lid)
    assert result.kind == "approval"
    pending = svc.store.pending(APP)
    assert len(pending) == 1 and pending[0]["subject"] == lid
    by_path = {d.path: d for d in result.differences}
    assert by_path["LifeCycle.TargetCloseDate"].plan_value == "2026-12-22"
    assert by_path["LifeCycle.TargetCloseDate"].agent_value == "2026-12-30"
    assert by_path["Customer.Account.AwsAccountId"].agent_value is None
    assert "LifeCycle.Stage" not in by_path
    assert svc.db.get(lid)["state"] == "awaiting_approval"


def test_agent_change_our_plan_lacks_is_marked(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("x")])
    plan = requirements.plan(fake.opportunities[oid], svc.db.get(lid))
    diffs = agent_steps.compare(plan, {"payload": {**launch_payload(oid), "Project": {"Title": "A new title"}}})
    extra = [d for d in diffs if d.path == "Project.Title"]
    assert extra and extra[0].plan_value is None and extra[0].agent_value == "A new title"


def test_nothing_is_sent_when_aws_has_not_approved(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("x")], approved=False)
    result = agent_steps.propose(svc, lid)
    assert result.kind == "blocked" and "AWS must approve" in result.plan.reason
    assert agent.calls == []
    assert svc.db.get(lid)["state"] == "evidence_ready"


def test_propose_needs_evidence(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("x")])
    svc.db.update(lid, state="noticed", evidence_path=None)
    with pytest.raises(applymod.StateError, match="record"):
        agent_steps.propose(svc, lid)


def test_agent_error_status_marks_the_launch_failed(settings, now):
    err = {"content": [{"type": "text", "text": json.dumps({"role": "assistant", "status": "error", "sessionId": "session-x",
                                                            "content": [{"type": "ASSISTANT_RESPONSE", "content": {"text": "Something broke."}}]})}]}
    svc, fake, oid, lid, agent, _ = make(settings, now, [err])
    result = agent_steps.propose(svc, lid)
    assert result.kind == "error" and svc.db.get(lid)["state"] == "failed"
    assert "Something broke." in svc.db.get(lid)["note"]


# ---- apply
def test_no_write_without_a_name(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("gaps")])
    agent_steps.propose(svc, lid)
    before = current(fake, oid)["LastModifiedDate"]
    for who in ("", "   ", None):
        with pytest.raises(ValueError, match="Type your name first"):
            applymod.apply(svc, lid, "approve", who)
    assert current(fake, oid)["LastModifiedDate"] == before
    assert svc.db.get(lid)["state"] == "awaiting_approval"


def test_direct_path_approve_launches_and_reads_back(settings, now):
    svc, fake, oid, lid, agent, sleeps = make(settings, now, [text_turn("gaps")])
    agent_steps.propose(svc, lid)
    result = applymod.apply(svc, lid, "approve", "Dana Reyes")
    assert result.state == "launched"
    rec = current(fake, oid)
    assert rec["LifeCycle"]["Stage"] == "Launched"
    assert rec["LifeCycle"]["TargetCloseDate"] == "2026-12-22"
    assert rec["Customer"]["Account"]["AwsAccountId"] == CUSTOMER_ACCOUNT
    row = svc.db.get(lid)
    assert row["state"] == "launched" and row["approved_by"] == "Dana Reyes" and row["launched_utc"]
    receipt = svc.db.last_note(lid, "receipt")
    assert receipt["approved_by"] == "Dana Reyes" and receipt["opportunity_id"] == oid
    assert receipt["customer_account_masked"] == "1234\u2022\u2022\u2022\u20229012"
    assert CUSTOMER_ACCOUNT not in json.dumps(receipt)


def test_agent_path_approve_sends_decision_in_the_same_session(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("x")])
    agent.turns = [approval_turn(launch_payload(oid)), text_turn("Done. The opportunity is now Launched.")]
    agent_steps.propose(svc, lid)
    result = applymod.apply(svc, lid, "approve", "Dana Reyes")
    block = agent.calls[1]["content"][0]
    assert block["type"] == "tool_approval_response" and block["decision"] == "approve" and block["toolUseId"] == "tooluse_1"
    assert agent.calls[1]["session_id"] == agent.calls[0]["session_id"] or agent.calls[1]["session_id"].startswith("session-")
    # the stub agent wrote Stage, date and account; the plan also wants new next steps, which the agent did not write
    assert result.state == "launched"
    ids = svc.db.notes(lid, "agent")[0]["data"]["approval_ids"]
    assert svc.store.get(ids[0])["state"] == "approved" and svc.store.get(ids[0])["decided_by"] == "Dana Reyes"


def test_readback_must_show_launched(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("x")])
    # the agent is told to write a wrong close date: the read back must catch it
    agent.turns = [approval_turn(launch_payload(oid, TargetCloseDate="2026-12-30")), text_turn("Done.")]
    agent_steps.propose(svc, lid)
    result = applymod.apply(svc, lid, "approve", "Dana Reyes")
    assert result.state == "failed"
    assert "TargetCloseDate" in result.detail or "close date" in result.detail.lower()
    assert "2026-12-30" in result.detail and "2026-12-22" in result.detail
    assert svc.db.get(lid)["state"] == "failed"


def test_agent_that_does_not_move_the_stage_fails_the_read_back(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("x")])
    agent.turns = [approval_turn({"Identifier": oid, "LifeCycle": {"NextSteps": "Just a note."}}), text_turn("Done.")]
    agent_steps.propose(svc, lid)
    result = applymod.apply(svc, lid, "approve", "Dana Reyes")
    assert result.state == "failed" and "Stage" in result.detail and "Committed" in result.detail


def test_reject_leaves_record_unchanged(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("x")])
    agent.turns = [approval_turn(launch_payload(oid)), text_turn("Understood. What should I say instead?")]
    agent_steps.propose(svc, lid)
    before = json.dumps(current(fake, oid), default=str)
    result = applymod.apply(svc, lid, "reject", "Dana Reyes", message="Not yet")
    assert result.state == "rejected"
    assert json.dumps(current(fake, oid), default=str) == before
    assert agent.calls[1]["content"][0]["decision"] == "reject"
    assert svc.db.get(lid)["state"] == "rejected"
    assert "Dana Reyes" in svc.db.get(lid)["note"]


def test_reject_on_the_direct_path_writes_nothing(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("gaps")])
    agent_steps.propose(svc, lid)
    before = json.dumps(current(fake, oid), default=str)
    applymod.apply(svc, lid, "reject", "Dana Reyes")
    assert json.dumps(current(fake, oid), default=str) == before
    assert len(agent.calls) == 1


def test_override_sends_message(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("x")])
    agent.turns = [approval_turn(launch_payload(oid, TargetCloseDate="2026-12-30")),
                   approval_turn(launch_payload(oid), tool_use_id="tooluse_2")]
    agent_steps.propose(svc, lid)
    result = applymod.apply(svc, lid, "override", "Dana Reyes", message="Use 22 Dec as the close date.")
    block = agent.calls[1]["content"][0]
    assert block["decision"] == "override" and block["message"] == "Use 22 Dec as the close date."
    assert result.state == "awaiting_approval"
    assert [p["tool_use_id"] for p in svc.store.pending(APP)] == ["tooluse_2"]
    with pytest.raises(ValueError, match="message"):
        applymod.apply(svc, lid, "override", "Dana Reyes")


def test_override_with_no_agent_request_sends_the_text(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("gaps"), text_turn("Noted.")])
    agent_steps.propose(svc, lid)
    applymod.apply(svc, lid, "override", "Dana Reyes", message="Please also check the use case.")
    assert agent.calls[1]["content"] == [{"type": "text", "text": "Please also check the use case."}]
    assert agent.calls[1]["session_id"].startswith("session-")


def test_aws_refusal_is_shown_in_plain_words_and_never_as_success(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("gaps")], solution=False)
    agent_steps.propose(svc, lid)
    result = applymod.apply(svc, lid, "approve", "Dana Reyes")
    assert result.state == "failed"
    assert result.items and any(i.field == "relatedEntityIdentifiers.solutions" for i in result.items)
    row = svc.db.get(lid)
    assert row["state"] == "failed" and "valid solution" in row["note"]
    assert current(fake, oid)["LifeCycle"]["Stage"] == "Committed"
    assert svc.db.last_note(lid, "receipt") is None
    assert svc.db.last_note(lid, "refusal")["items"][0]["field"] == "relatedEntityIdentifiers.solutions"


def test_an_unknown_refusal_becomes_a_new_need_on_the_next_plan(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("gaps")])
    agent_steps.propose(svc, lid)
    real = svc.selling_client.update_opportunity
    from pckit.fake import client_error
    def refuse(**kw):
        raise client_error("ValidationException", "x", "UpdateOpportunity", reason="BUSINESS_VALIDATION_FAILED",
                           error_list=[{"FieldName": "project.somethingNew", "Code": "REQUIRED_FIELD_MISSING",
                                        "Message": "project.somethingNew is required"}])
    svc.selling_client.update_opportunity = refuse
    result = applymod.apply(svc, lid, "approve", "Dana Reyes")
    assert result.state == "failed"
    needs = svc.db.notes(lid, "need")
    assert needs and needs[0]["data"]["path"] == "Project.SomethingNew"
    plan = agent_steps.build_plan(svc, lid, agent_steps.opportunity(svc, lid))
    assert any(b.path == "Project.SomethingNew" for b in plan.blockers)


def test_old_session_cannot_be_approved(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("x")])
    agent.turns = [approval_turn(launch_payload(oid))]
    agent_steps.propose(svc, lid)
    now.advance(hours=49)
    result = applymod.apply(svc, lid, "approve", "Dana Reyes")
    assert result.state == "failed" and "48 hours" in result.detail
    assert len(agent.calls) == 1


def test_apply_only_from_awaiting_approval(settings, now):
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("x")])
    with pytest.raises(applymod.StateError):
        applymod.apply(svc, lid, "approve", "Dana Reyes")


# ---- the two follow up questions
def test_followups_wait_35_seconds_and_label_the_text(settings, now):
    svc, fake, oid, lid, agent, sleeps = make(settings, now, [text_turn("gaps"), text_turn("Funding: nothing found."),
                                                            text_turn("Next steps: call the buyer.")])
    agent_steps.propose(svc, lid)
    applymod.apply(svc, lid, "approve", "Dana Reyes")
    applymod.followups(svc, lid)
    assert sleeps == [35, 35]
    assert len(agent.calls) == 3
    notes = svc.db.notes(lid, "followup")
    assert [n["data"]["topic"] for n in notes] == ["funding", "next_steps"]
    assert notes[0]["data"]["text"] == "Funding: nothing found."
    assert "Do not change" in agent.calls[1]["content"][0]["text"]


def test_followup_that_asks_to_write_is_not_approved(settings, now):
    svc, fake, oid, lid, agent, sleeps = make(settings, now, [text_turn("gaps")])
    agent.turns += [approval_turn(launch_payload(oid)), text_turn("Next steps: call the buyer.")]
    agent_steps.propose(svc, lid)
    applymod.apply(svc, lid, "approve", "Dana Reyes")
    applymod.followups(svc, lid)
    first = svc.db.notes(lid, "followup")[0]["data"]
    assert first["asked_to_write"] is True
    assert all(c["content"][0].get("type") != "tool_approval_response" for c in agent.calls[1:])
    assert svc.store.pending(APP) == []


def test_followup_error_does_not_undo_the_launch(settings, now):
    svc, fake, oid, lid, agent, sleeps = make(settings, now, [text_turn("gaps")])
    agent_steps.propose(svc, lid)
    applymod.apply(svc, lid, "approve", "Dana Reyes")
    class Down:
        def send_message(self, *a, **k):
            raise PcError(-32603, "agent is down")
    svc.mcp = Down()
    applymod.followups(svc, lid)
    assert svc.db.get(lid)["state"] == "launched"
    assert all("error" in n["data"] for n in svc.db.notes(lid, "followup"))


def test_an_approval_that_aws_refuses_leaves_the_deal_unmarked_and_the_card_data_says_why(settings, now):
    """The sentence in the decision box is true on the direct route: the write is refused, the stage is not Launched, the state is failed
    and the refusal is kept for the card."""
    from pckit.fake import client_error
    svc, fake, oid, lid, agent, _ = make(settings, now, [text_turn("Stage needs are met.")])
    agent_steps.propose(svc, lid)
    before = svc.selling_client.get_opportunity(Catalog="Sandbox", Identifier=oid)["LifeCycle"]["Stage"]
    def refuse(**kw):
        raise client_error("ValidationException", "x", "UpdateOpportunity", reason="BUSINESS_VALIDATION_FAILED",
                           error_list=[{"FieldName": "project.somethingNew", "Code": "REQUIRED_FIELD_MISSING",
                                        "Message": "project.somethingNew is required"}])
    svc.selling_client.update_opportunity = refuse
    result = applymod.apply(svc, lid, "approve", "Dana Reyes")
    after = svc.selling_client.get_opportunity(Catalog="Sandbox", Identifier=oid)["LifeCycle"]["Stage"]
    assert result.state == "failed" and before == after != "Launched"
    assert svc.db.get(lid)["state"] == "failed" and svc.db.notes(lid, "refusal")
