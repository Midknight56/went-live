"""Build the proof that a customer's stack is live: a raw record and a short text for the agent."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

from pckit.config import Settings

from . import roles
from .db import Db

EVENTS_KEPT = 20


def _default(value):
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _clean_stack(stack: dict) -> dict:
    stack = {k: v for k, v in stack.items() if k != "ResponseMetadata"}
    # Keep the names of the parameters, never their values.
    stack["Parameters"] = [{"ParameterKey": p.get("ParameterKey")} for p in stack.get("Parameters", [])]
    return stack


def _clean_event(event: dict) -> dict:
    return {k: v for k, v in event.items() if k not in ("ResourceProperties", "ResponseMetadata")}


def _types(resources: list[dict]) -> str:
    kinds = sorted({r.get("ResourceType", "unknown") for r in resources})
    return f"{len(resources)} ({', '.join(kinds)})" if resources else "0"


def build(settings: Settings, db: Db, launch_id: str, role_arn: str, customer_name: str,
          out_dir: Path | str | None = None, cfn=None) -> Path:
    """Read the stack as the deploy role, write `launch-<id>.json` and `launch-<id>.txt`. Returns the text file."""
    row = db.get(launch_id)
    if not row["live_utc"]:
        raise ValueError("This stack is not live yet, so there is nothing to record.")
    cfn = cfn if cfn is not None else roles.cloudformation(settings, role_arn, row["region"])
    stack = cfn.describe_stacks(StackName=row["stack_id"])["Stacks"][0]
    events = cfn.describe_stack_events(StackName=row["stack_id"]).get("StackEvents", [])[:EVENTS_KEPT]
    resources = cfn.describe_stack_resources(StackName=row["stack_id"]).get("StackResources", [])
    raw = {"launch_id": launch_id, "opportunity_id": row["opportunity_id"], "customer_account": row["customer_account"],
           "run_id": row["run_id"], "live_utc": row["live_utc"], "stack": _clean_stack(stack),
           "events": [_clean_event(e) for e in events],
           "resources": [{k: v for k, v in r.items() if k != "ResponseMetadata"} for r in resources]}
    out = Path(out_dir) if out_dir else settings.data_dir / "evidence"
    out.mkdir(parents=True, exist_ok=True)
    raw_path = out / f"launch-{launch_id}.json"
    data = json.dumps(raw, indent=2, sort_keys=True, default=_default).encode("utf-8")
    raw_path.write_bytes(data)
    sha = hashlib.sha256(data).hexdigest()
    live = datetime.fromisoformat(row["live_utc"]).strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "Went Live record",
        f"Customer: {customer_name}",
        f"Opportunity: {row['opportunity_id']}",
        f"AWS account: {row['customer_account']}",
        f"Went live (UTC): {live}",
        f"Stack: {stack.get('StackName', row['stack_id'])}",
        f"Region: {row['region']}",
        f"Stack status: {stack.get('StackStatus')}",
        f"Resources: {_types(resources)}",
        f"Pipeline run: {row['run_id']}",
        f"Raw record: {raw_path.name}",
        f"Raw record SHA-256: {sha}",
    ]
    text_path = out / f"launch-{launch_id}.txt"
    text_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    db.update(launch_id, evidence_path=str(text_path), evidence_sha256=sha, state="evidence_ready", note=None)
    return text_path
