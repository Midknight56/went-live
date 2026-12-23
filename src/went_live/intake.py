"""Notice a deploy, then watch its stack until it is live or failed."""
from __future__ import annotations

import re
import time
from collections.abc import Callable
from datetime import datetime, timezone

from pckit import clock
from pckit.config import Settings

from . import roles
from .db import Db

OPPORTUNITY_ID = re.compile(r"O[0-9]{1,19}")
ACCOUNT_ID = re.compile(r"[0-9]{12}")
LIVE_STATUSES = ("CREATE_COMPLETE", "UPDATE_COMPLETE")


def notify(db: Db, opportunity_id: str, customer_account: str, stack_id: str, region: str, run_id: str,
           source: str = "pipeline") -> str:
    """Record that a deploy happened. A repeat of the same stack returns the first launch id."""
    if not OPPORTUNITY_ID.fullmatch(opportunity_id or ""):
        raise ValueError("The opportunity id must look like O followed by 1 to 19 digits.")
    if not ACCOUNT_ID.fullmatch(customer_account or ""):
        raise ValueError("The customer account must be 12 digits.")
    if not (stack_id or "").strip():
        raise ValueError("The stack id is empty. Give the stack name or its id.")
    if not (region or "").strip():
        raise ValueError("The region is empty.")
    return db.insert(opportunity_id, customer_account, source, stack_id.strip(), region.strip(), run_id or "")


def _go_live_time(stack: dict) -> datetime:
    when = stack.get("LastUpdatedTime") or stack.get("CreationTime")
    if when is None:
        return clock.utcnow()
    return when.astimezone(timezone.utc) if when.tzinfo else when.replace(tzinfo=timezone.utc)


def watch_stack(settings: Settings, db: Db, launch_id: str, role_arn: str, poll_seconds: float = 15,
                max_seconds: float = 1800, cfn=None, sleep: Callable[[float], None] = time.sleep) -> str:
    """Ask for the stack until its status ends in _COMPLETE or _FAILED. Returns the new state of the launch.

    CREATE_COMPLETE and UPDATE_COMPLETE set the go live time. Any other end makes the launch `not_live`."""
    row = db.get(launch_id)
    cfn = cfn if cfn is not None else roles.cloudformation(settings, role_arn, row["region"])
    waited = 0.0
    while True:
        stack = cfn.describe_stacks(StackName=row["stack_id"])["Stacks"][0]
        status = stack["StackStatus"]
        if status.endswith("_COMPLETE") or status.endswith("_FAILED"):
            break
        if waited >= max_seconds:
            db.update(launch_id, state="not_live",
                      note=f"The stack was still {status} after {int(max_seconds)} seconds.")
            return "not_live"
        sleep(poll_seconds)
        waited += poll_seconds
    if status in LIVE_STATUSES:
        again = "noticed" if row["state"] == "not_live" else row["state"]
        db.update(launch_id, live_utc=_go_live_time(stack).isoformat(), note=None, state=again)
        return again
    reason = stack.get("StackStatusReason") or "No reason given."
    db.update(launch_id, state="not_live", note=f"The stack ended as {status}. {reason}")
    return "not_live"
