from datetime import datetime, timezone
from decimal import Decimal

import pytest

from pckit.fake import FakePartnerCentral
from tests.helpers import add
from went_live import tiers

NOW = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)


def launched(fake, close, **kw):
    oid = add(fake, stage="Launched", **kw)
    fake.touch(oid, {"LifeCycle": {"TargetCloseDate": close}})
    return oid


def run(settings, fake, now=NOW):
    return tiers.meter(settings, now=now, client=fake.client("partnercentral-selling"))


def test_tiers_file_is_the_one_read_on_19_dec():
    data = tiers.load_tiers()
    assert data["read_on"].isoformat() == "2026-12-19" if hasattr(data["read_on"], "isoformat") else data["read_on"] == "2026-12-19"
    assert [t["name"] for t in data["tiers"]] == ["Select", "Advanced", "Premier"]
    assert [t["launched"] for t in data["tiers"]] == [3, 20, 50]
    assert [t["total_mrr_usd"] for t in data["tiers"]] == [1500, 10000, 50000]


def test_meter_counts_last_365_days(settings):
    fake = FakePartnerCentral()
    launched(fake, "2026-12-22")   # today
    launched(fake, "2025-12-22")   # exactly 365 days ago: counted
    launched(fake, "2025-12-21")   # 366 days ago: not counted
    launched(fake, "2026-12-23")   # tomorrow: not counted
    add(fake, stage="Committed")   # not launched
    assert run(settings, fake).launched == 2


def test_meter_sums_usd_monthly_only(settings):
    fake = FakePartnerCentral()
    launched(fake, "2026-11-01", spend="1000.50")
    launched(fake, "2026-11-02", spend="500.25")
    launched(fake, "2026-11-03", spend="900.00", currency="EUR")
    launched(fake, "2026-11-04", spend="7000.00", frequency="Annually")
    m = run(settings, fake)
    assert str(m.mrr_usd) == "1500.75"
    assert len(m.other_spend) == 2
    assert {o["currency"] for o in m.other_spend} == {"EUR", "USD"}


def test_meter_shows_source_and_date(settings):
    m = run(settings, FakePartnerCentral())
    assert m.source == "https://aws.amazon.com/partners/services-tiers/"
    assert m.read_on == "2026-12-19"
    assert m.note == "Counted from your records. AWS decides tiers."


def test_meter_points_at_the_next_tier(settings):
    fake = FakePartnerCentral()
    launched(fake, "2026-11-01", spend="400.00")
    launched(fake, "2026-11-02", spend="400.00")
    m = run(settings, fake)
    assert m.current_tier is None
    assert m.next_tier["name"] == "Select"
    assert m.next_tier["launched_gap"] == 1
    assert str(m.next_tier["mrr_gap"]) == "700.00"
    assert 0.5 < m.fraction < 0.6   # 2 of 3 launched, 800 of 1500: the lower is 800/1500


def test_meter_reaches_select(settings):
    fake = FakePartnerCentral()
    for day in (1, 2, 3):
        launched(fake, f"2026-11-0{day}", spend="600.00")
    m = run(settings, fake)
    assert m.current_tier == "Select"
    assert m.next_tier["name"] == "Advanced"


def test_empty_meter(settings):
    m = run(settings, FakePartnerCentral())
    assert m.launched == 0 and str(m.mrr_usd) == "0" and m.fraction == 0.0


def test_program_progress_counts_launched_only_and_says_so(settings):
    fake = FakePartnerCentral()
    launched(fake, "2026-11-01")
    m = run(settings, fake)
    assert m.program["name"] == "ISV Accelerate"
    assert m.program["launched"] == 1 and m.program["launched_needed"] == 5
    assert "not counted" in m.program["note"]


def test_the_next_tier_line_says_which_part_is_still_open():
    both = {"name": "Select", "launched_gap": 1, "mrr_gap": Decimal("200")}
    money_done = {"name": "Select", "launched_gap": 1, "mrr_gap": Decimal("0")}
    launches_done = {"name": "Select", "launched_gap": 0, "mrr_gap": Decimal("200")}
    assert tiers.next_tier_line(both) == "Next tier Select: 1 more launched and $200.00 more a month."
    assert tiers.next_tier_line(money_done) == "Next tier Select: 1 more launched. The monthly amount is reached."
    assert tiers.next_tier_line(launches_done) == "Next tier Select: $200.00 more a month. The number of launched deals is reached."
    for line in (tiers.next_tier_line(both), tiers.next_tier_line(money_done), tiers.next_tier_line(launches_done)):
        assert "$0.00" not in line and " 0 more" not in line


def test_the_empty_launched_lane_says_what_the_meter_counts():
    first = "No deal launched through Went Live yet."
    assert tiers.launched_lane_note(0) == first
    assert tiers.launched_lane_note(2) == first + " The meter counts every launched deal in your account."
