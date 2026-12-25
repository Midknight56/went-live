"""The tier meter: how far the launched deals take the partner toward the next AWS tier.

The numbers come from `tiers.yaml` (a source and a read date are in it). AWS decides tiers, not this page."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import yaml

from pckit import clock, selling
from pckit.config import Settings

TIERS_FILE = Path(__file__).with_name("tiers.yaml")
WINDOW_DAYS = 365
NOTE = "Counted from your records. AWS decides tiers."


def money_text(value) -> str:
    return f"${Decimal(str(value)):,.2f}"


def next_tier_line(next_tier: dict) -> str:
    """The line under the meter that says what is still open for the next tier. The board and the command line use this one function."""
    name, launched, money = next_tier["name"], next_tier["launched_gap"], next_tier["mrr_gap"]
    if launched and money:
        return f"Next tier {name}: {launched} more launched and {money_text(money)} more a month."
    if launched:
        return f"Next tier {name}: {launched} more launched. The monthly amount is reached."
    if money:
        return f"Next tier {name}: {money_text(money)} more a month. The number of launched deals is reached."
    return f"The deal numbers for {name} are reached. AWS decides tiers."


def launched_lane_note(launched: int) -> str:
    """What the empty Launched lane says. The meter counts launched deals from the whole account, not only the ones Went Live moved."""
    first = "No deal launched through Went Live yet."
    return first + (" The meter counts every launched deal in your account." if launched else "")


@dataclass
class Meter:
    launched: int
    mrr_usd: Decimal
    other_spend: list[dict]
    current_tier: str | None
    next_tier: dict | None
    fraction: float
    source: str
    read_on: str
    note: str = NOTE
    program: dict | None = None
    tiers: list[dict] = field(default_factory=list)


def load_tiers(path: Path | str = TIERS_FILE) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def _close_date(summary: dict) -> date | None:
    text = (summary.get("LifeCycle") or {}).get("TargetCloseDate")
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None


def meter(settings: Settings, now: datetime | None = None, client=None, tiers_path: Path | str = TIERS_FILE) -> Meter:
    """Count Launched deals whose close date is in the last 365 days, and add their monthly USD spend."""
    data = load_tiers(tiers_path)
    today = (now or clock.utcnow()).astimezone(timezone.utc).date()
    first = today - timedelta(days=WINDOW_DAYS)
    launched, mrr, other = 0, Decimal("0"), []
    for summary in selling.list_opportunities(settings, stages=["Launched"], client=client):
        closed = _close_date(summary)
        if closed is None or not (first <= closed <= today):
            continue
        launched += 1
        for spend in (summary.get("Project") or {}).get("ExpectedCustomerSpend") or []:
            try:
                amount = Decimal(str(spend.get("Amount")))
            except InvalidOperation:
                continue
            if spend.get("CurrencyCode") == "USD" and spend.get("Frequency") == "Monthly":
                mrr += amount
            else:
                other.append({"opportunity": summary.get("Id"), "amount": str(amount),
                              "currency": spend.get("CurrencyCode"), "frequency": spend.get("Frequency")})
    current, upcoming = None, None
    for tier in data["tiers"]:
        if launched >= tier["launched"] and mrr >= tier["total_mrr_usd"]:
            current = tier["name"]
        elif upcoming is None:
            upcoming = tier
    next_tier, fraction = None, 1.0
    if upcoming is not None:
        need_mrr = Decimal(str(upcoming["total_mrr_usd"]))
        next_tier = {"name": upcoming["name"], "launched_needed": upcoming["launched"], "mrr_needed": need_mrr,
                     "launched_gap": max(0, upcoming["launched"] - launched), "mrr_gap": max(Decimal("0"), need_mrr - mrr)}
        fraction = min(1.0, launched / upcoming["launched"], float(mrr / need_mrr))
    program = None
    if data.get("programs"):
        p = data["programs"][0]
        program = {"name": p["name"], "launched": launched, "launched_needed": p["launched_in_12_months"],
                   "qualified_needed": p["qualified_in_12_months"], "source": p["source"],
                   "note": f"AWS also asks for {p['qualified_in_12_months']} qualified deals in 12 months. They are not counted here."}
    return Meter(launched=launched, mrr_usd=mrr, other_spend=other, current_tier=current, next_tier=next_tier,
                 fraction=fraction, source=data["source"], read_on=str(data["read_on"]), program=program,
                 tiers=data["tiers"])
