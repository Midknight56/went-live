import json

import pytest
from botocore.exceptions import ClientError

from pckit.fake import FakePartnerCentral, client_error
from tests.helpers import add, launch_row
from went_live import requirements


@pytest.fixture
def fake():
    return FakePartnerCentral()


def record(fake, oid):
    return fake.client("partnercentral-selling").get_opportunity(Catalog="Sandbox", Identifier=oid)


def changes_by_path(plan):
    return {c.path: c for c in plan.changes}


def test_requirements_file_says_it_is_partial():
    data = requirements.load()
    assert data["status"].startswith("partial")
    assert "22 Dec 2026" in data["status"]
    paths = {r["path"] for r in data["requirements"]}
    assert {"Project.CustomerUseCase", "Project.SalesActivities", "Customer.Account.Address.StateOrRegion",
            "RelatedEntityIdentifiers.Solutions"} <= paths


def test_plan_from_probe_file(fake):
    oid = add(fake)
    plan = requirements.plan(record(fake, oid), launch_row(oid))
    got = changes_by_path(plan)
    assert set(got) == {"LifeCycle.Stage", "LifeCycle.TargetCloseDate", "Customer.Account.AwsAccountId",
                        "LifeCycle.NextSteps"}
    assert got["LifeCycle.Stage"].before == "Committed" and got["LifeCycle.Stage"].after == "Launched"
    assert got["LifeCycle.TargetCloseDate"].before == "2027-01-31"
    assert got["Customer.Account.AwsAccountId"].before is None
    assert got["Customer.Account.AwsAccountId"].after == "123456789012"
    assert plan.blockers == []
    assert plan.reason is None


def test_close_date_is_utc_date_of_go_live(fake):
    oid = add(fake)
    # 23:30 on 31 Dec in a zone 5 hours behind UTC is already 1 Jan in UTC.
    plan = requirements.plan(record(fake, oid), launch_row(oid, live_utc="2026-12-31T23:30:00-05:00"))
    assert changes_by_path(plan)["LifeCycle.TargetCloseDate"].after == "2027-01-01"


def test_next_steps_say_who_and_when(fake):
    oid = add(fake)
    plan = requirements.plan(record(fake, oid), launch_row(oid))
    text = changes_by_path(plan)["LifeCycle.NextSteps"].after
    assert text.startswith("Launched on 2026-12-22. Review after 30 days on 2027-01-21 with Maya Okafor, owner Pat Owner.")


def test_next_steps_cut_to_255(fake):
    oid = add(fake)
    opp = record(fake, oid)
    opp["Customer"]["Contacts"][0]["LastName"] = "Z" * 400
    text = changes_by_path(requirements.plan(opp, launch_row(oid)))["LifeCycle.NextSteps"].after
    assert len(text) == 255


def test_no_plan_when_not_approved_by_aws(fake):
    oid = add(fake, approved=False)
    plan = requirements.plan(record(fake, oid), launch_row(oid))
    assert plan.changes == []
    assert "AWS must approve" in plan.reason
    assert "Pending Submission" in plan.reason


def test_missing_fields_become_blockers_with_the_field_named(fake):
    oid = add(fake, use_case=None, state=None, sales=False, solution=False)
    plan = requirements.plan(record(fake, oid), launch_row(oid))
    got = {b.path: b for b in plan.blockers}
    assert set(got) == {"Project.CustomerUseCase", "Project.SalesActivities", "Customer.Account.Address.StateOrRegion",
                        "RelatedEntityIdentifiers.Solutions"}
    assert got["Project.CustomerUseCase"].locked is False
    assert got["Customer.Account.Address.StateOrRegion"].locked is True
    assert "locked" in got["Customer.Account.Address.StateOrRegion"].text


def test_already_launched_has_nothing_to_change(fake):
    oid = add(fake)
    opp = record(fake, oid)
    opp["LifeCycle"]["Stage"] = "Launched"
    opp["LifeCycle"]["TargetCloseDate"] = "2026-12-22"
    opp["Customer"]["Account"]["AwsAccountId"] = "123456789012"
    opp["LifeCycle"]["NextSteps"] = requirements.next_steps(opp, launch_row(oid))
    plan = requirements.plan(opp, launch_row(oid))
    assert plan.changes == [] and plan.already_launched


def test_changes_become_a_nested_update(fake):
    oid = add(fake)
    plan = requirements.plan(record(fake, oid), launch_row(oid))
    nested = requirements.as_update(plan)
    assert nested["LifeCycle"]["Stage"] == "Launched"
    assert nested["Customer"]["Account"]["AwsAccountId"] == "123456789012"


def test_unknown_refusal_is_a_new_need_not_a_crash():
    error = client_error("ValidationException", "A rule nobody has seen.", "UpdateOpportunity",
                         reason="BUSINESS_VALIDATION_FAILED",
                         error_list=[{"FieldName": "project.somethingNew", "Code": "REQUIRED_FIELD_MISSING",
                                      "Message": "project.somethingNew is <b>required</b> &amp; must be set."}])
    items = requirements.explain_refusal(error)
    assert items == [requirements.RefusalItem(field="project.somethingNew", code="REQUIRED_FIELD_MISSING",
                                              text="project.somethingNew is required & must be set.")]


def test_refusal_without_a_list_still_shows_the_text():
    error = client_error("ValidationException", "Plain refusal with no list.", "UpdateOpportunity")
    items = requirements.explain_refusal(error)
    assert len(items) == 1 and items[0].text == "Plain refusal with no list." and items[0].field is None


def test_refusal_of_something_that_is_not_aws_error_does_not_crash():
    items = requirements.explain_refusal(RuntimeError("odd"))
    assert items and "odd" in items[0].text


def test_learned_need_is_shown_as_a_blocker(fake):
    oid = add(fake)
    opp = record(fake, oid)
    learned = [{"id": "x", "path": "Project.SomethingNew", "check": "present", "locked_after_approval": False,
                "code": "REQUIRED_FIELD_MISSING", "plain": "AWS also needs project.somethingNew."}]
    plan = requirements.plan(opp, launch_row(oid), requirements=requirements.load(extra=learned))
    assert any(b.path == "Project.SomethingNew" for b in plan.blockers)


def test_refusal_names_map_to_real_field_names():
    assert requirements.path_of("project.customerUseCase") == "Project.CustomerUseCase"
    assert requirements.path_of("customer.account.address.stateOrRegion") == "Customer.Account.Address.StateOrRegion"


def test_known_need_is_not_added_twice_and_a_new_one_is():
    items = [requirements.RefusalItem("project.customerUseCase", "REQUIRED_FIELD_MISSING", "needed"),
             requirements.RefusalItem("project.somethingNew", "REQUIRED_FIELD_MISSING", "needed too")]
    found = requirements.needs_from_refusal(items)
    assert [n["path"] for n in found] == ["Project.SomethingNew"]


def test_blockers_carry_the_values_the_service_accepts(fake):
    oid = add(fake, use_case=None)
    plan = requirements.plan(record(fake, oid), launch_row(oid))
    blocker = next(b for b in plan.blockers if b.path == "Project.CustomerUseCase")
    assert "Containers & Serverless" in blocker.allowed and len(blocker.allowed) > 30


def test_the_agents_list_of_solution_kinds_is_a_lead_not_a_fact():
    data = requirements.load()
    lead = data["agent_leads"][0]
    assert lead["status"] == "said by the agent, not proven by the API"
    assert "S-" in lead["text"] and "soln-" in lead["text"] and "prod-" in lead["text"]
    solution = next(r for r in data["requirements"] if r["id"] == "solution")
    assert "said by the agent, not proven by the API" in solution["agent_lead"]


def test_the_solution_blocker_shows_the_lead_with_its_label(fake):
    oid = add(fake, solution=False)
    plan = requirements.plan(record(fake, oid), launch_row(oid))
    text = next(b.text for b in plan.blockers if b.path == "RelatedEntityIdentifiers.Solutions")
    assert "Partner Solution (S-" in text and "said by the agent, not proven by the API" in text
