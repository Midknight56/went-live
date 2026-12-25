"""The same checks on the in memory stand in and, when asked, on the real Sandbox.

Set PCKIT_CONTRACT_LIVE=yes and have the key file to run the live half. The live half makes one fictional
opportunity in the Sandbox. It sends no agent message."""
import os
import uuid

import pytest
from botocore.exceptions import ClientError

from pckit import aws, selling
from pckit.fake import FakePartnerCentral
from tests.helpers import body
from went_live import requirements, runtime

LIVE = os.environ.get("PCKIT_CONTRACT_LIVE") == "yes" and runtime.key_file() is not None and runtime.key_file().exists()


class World:
    def __init__(self, kind, settings):
        self.kind, self.settings = kind, settings
        self.made: list[str] = []
        if kind == "fake":
            self.fake = FakePartnerCentral()
            self.client = self.fake.client("partnercentral-selling")
        else:
            self.client = aws.client(settings, "partnercentral-selling")

    def make_approved(self, **kw) -> str:
        """A fictional opportunity at Committed with no valid solution, approved by the Sandbox's AWS side."""
        data = body(stage="Prospect", **kw)
        data["PartnerOpportunityIdentifier"] = "wl-contract-" + uuid.uuid4().hex[:8]
        made = selling.create_opportunity(self.settings, data, client=self.client)
        oid = made["Id"]
        self.made.append(oid)
        selling.submit_co_sell(self.settings, oid, client=self.client)
        selling.play_aws_review(self.settings, oid, "Approved", client=self.client)
        return oid


@pytest.fixture(params=["fake"] + (["live"] if LIVE else []))
def world(request, settings):
    live_settings = runtime.settings_from_env() if request.param == "live" else settings
    w = World(request.param, live_settings)
    yield w
    if w.kind == "live" and w.made:   # retire every record this run made, with the kit's helper
        import time
        from went_live import retire
        retire.retire(w.settings, w.made, wait=lambda: time.sleep(1))


def test_contract_launched_is_refused_with_named_fields(world):
    oid = world.make_approved(use_case=None, sales=False)
    with pytest.raises(ClientError) as caught:
        selling.update_opportunity(world.settings, oid, {"LifeCycle": {"Stage": "Launched"}}, client=world.client)
    items = requirements.explain_refusal(caught.value)
    assert items and all(i.text for i in items)
    named = [i for i in items if i.field]
    assert named, "the refusal named no field"
    known = {r["path"] for r in requirements.load()["requirements"]}
    unknown = [requirements.path_of(i.field) for i in named if requirements.path_of(i.field) not in known]
    # A field we have not seen is allowed. It must turn into a new need, never into a crash.
    needs = requirements.needs_from_refusal(named)
    assert {n["path"] for n in needs} == set(unknown)


def test_contract_a_small_edit_to_an_approved_record_is_accepted(world):
    oid = world.make_approved()
    selling.update_opportunity(world.settings, oid, {"LifeCycle": {"NextSteps": "Call the buyer on Friday."}},
                               client=world.client)
    again = selling.get_opportunity(world.settings, oid, client=world.client)
    assert again["LifeCycle"]["NextSteps"] == "Call the buyer on Friday."


def test_contract_the_read_back_shows_the_fields_the_plan_uses(world):
    oid = world.make_approved()
    record = selling.get_opportunity(world.settings, oid, client=world.client)
    for path in ("LifeCycle.Stage", "LifeCycle.TargetCloseDate", "LifeCycle.ReviewStatus", "LifeCycle.NextSteps"):
        node = record
        for part in path.split("."):
            assert part in node, path
            node = node[part]
    assert record["LifeCycle"]["ReviewStatus"] == "Approved"
