import pytest

from pckit import guard
from pckit.fake import FakePartnerCentral
from tests.helpers import add, body
from went_live import retire


def make(fake, identifier, approved=True):
    oid = add(fake, approved=approved)
    fake.opportunities[oid]["PartnerOpportunityIdentifier"] = identifier
    return oid


def stage(fake, oid):
    return fake.opportunities[oid]["LifeCycle"]["Stage"]


def test_a_record_we_made_is_closed_with_a_reason(settings):
    fake = FakePartnerCentral()
    oid = make(fake, "wl-smoke-ab12cd34")
    out = retire.retire(settings, [oid], client=fake.client("partnercentral-selling"))
    assert out[0]["closed"] is True
    assert stage(fake, oid) == "Closed Lost"
    assert fake.opportunities[oid]["LifeCycle"].get("ClosedLostReason")


def test_a_record_that_was_not_approved_is_approved_then_closed(settings):
    fake = FakePartnerCentral()
    oid = make(fake, "wl-live-ab12cd34", approved=False)
    out = retire.retire(settings, [oid], client=fake.client("partnercentral-selling"))
    assert out[0]["steps"] == ["approve", "close"] and stage(fake, oid) == "Closed Lost"


def test_a_record_of_the_seed_set_is_never_touched(settings):
    fake = FakePartnerCentral()
    seed = make(fake, "sbw:week-of-pipeline:acme")
    stranger = make(fake, "someone-elses-record")
    mine = make(fake, "wl-contract-ab12cd34")
    before = {oid: dict(fake.opportunities[oid]["LifeCycle"]) for oid in (seed, stranger)}
    out = {r["id"]: r for r in retire.retire(settings, [seed, stranger, mine], client=fake.client("partnercentral-selling"))}
    assert out[seed]["closed"] is False and "seed set" in out[seed]["skipped"]
    assert out[stranger]["closed"] is False and "not made by Went Live" in out[stranger]["skipped"]
    assert out[mine]["closed"] is True
    for oid in (seed, stranger):
        assert fake.opportunities[oid]["LifeCycle"] == before[oid]


def test_an_error_on_one_record_does_not_stop_the_next(settings):
    fake = FakePartnerCentral()
    first = make(fake, "wl-smoke-aaaaaaaa")
    second = make(fake, "wl-smoke-bbbbbbbb")
    out = retire.retire(settings, ["O0000000001", first, second], client=fake.client("partnercentral-selling"))
    assert [r["closed"] for r in out] == [False, True, True]
    assert "error" in out[0] or "skipped" in out[0]


def test_the_live_catalog_is_refused(settings):
    from dataclasses import replace
    with pytest.raises(guard.LiveCatalogRefused):
        retire.retire(replace(settings, catalog="AWS"), ["O1"], client=FakePartnerCentral().client("partnercentral-selling"))


def test_the_wait_runs_before_each_write(settings):
    fake = FakePartnerCentral()
    oid = make(fake, "wl-smoke-cccccccc", approved=False)
    waits = []
    retire.retire(settings, [oid], client=fake.client("partnercentral-selling"), wait=lambda: waits.append(1))
    assert len(waits) == 2   # one before the approve, one before the close
