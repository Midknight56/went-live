"""The person's decision, and what follows it. Nothing here writes to Partner Central without a named person."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from botocore.exceptions import ClientError

from pckit import clock, redact, selling
from pckit.errors import ApprovalExpired, PcError

from . import agent_steps, requirements
from .requirements import Plan, RefusalItem
from .services import APP, Services, StateError

DECISIONS = ("approve", "reject", "override")
FOLLOWUPS = (
    ("funding", "The opportunity {oid} is now Launched. Check whether it qualifies for any AWS funding at this stage. "
                "Say what you found and what you could not check. Do not change the record."),
    ("next_steps", "What are the next steps for opportunity {oid} after launch? Do not change the record."),
)


@dataclass
class ApplyResult:
    state: str
    detail: str = ""
    items: list[RefusalItem] = field(default_factory=list)


def _need_by(by) -> str:
    if not by or not str(by).strip():
        raise ValueError("Type your name first. The deal is not changed without one.")
    return str(by).strip()


def _shown(value):
    """Account numbers never reach a screen or a saved receipt in full."""
    return redact.mask_text(value) if isinstance(value, str) else value


def _pending(services: Services, launch_id: str) -> list[dict]:
    return [a for a in services.store.pending(APP) if a["subject"] == launch_id]


def _differences(opp: dict, row: dict) -> list[str]:
    """What the record still gets wrong after the write. Empty means it reads Launched with the right proof."""
    wrong = []
    stage = (opp.get("LifeCycle") or {}).get("Stage")
    if stage != "Launched":
        wrong.append(f"Stage reads {stage}, expected Launched.")
    expected = requirements._live_date(row).isoformat()
    closed = (opp.get("LifeCycle") or {}).get("TargetCloseDate")
    if closed != expected:
        wrong.append(f"Close date (LifeCycle.TargetCloseDate) reads {closed}, expected {expected}.")
    account = ((opp.get("Customer") or {}).get("Account") or {}).get("AwsAccountId")
    if account != row["customer_account"]:
        shown = redact.mask_account(account) if account and len(account) == 12 else account
        wrong.append(f"Customer AWS account reads {shown}, expected {redact.mask_account(row['customer_account'])}.")
    return wrong


def _fail(services: Services, launch_id: str, detail: str, items=None) -> ApplyResult:
    services.db.update(launch_id, state="failed", note=detail)
    return ApplyResult("failed", detail, items or [])


def _expired(services: Services, launch_id: str, exc: ApprovalExpired) -> ApplyResult:
    return _fail(services, launch_id, f"{exc.message} Ask the agent again.")


def _refused(services: Services, launch_id: str, exc: ClientError) -> ApplyResult:
    items = requirements.explain_refusal(exc)
    services.db.add_note(launch_id, "refusal", {"items": [asdict(i) for i in items]})
    for need in requirements.needs_from_refusal(items, requirements.load(extra=agent_steps.learned_needs(services, launch_id))):
        services.db.add_note(launch_id, "need", need)
    lines = [f"{i.field + ': ' if i.field else ''}{i.text}" for i in items]
    return _fail(services, launch_id, "AWS refused the update. " + " ".join(lines), items)


def apply(services: Services, launch_id: str, decision: str, by, message: str | None = None) -> ApplyResult:
    by = _need_by(by)
    if decision not in DECISIONS:
        raise ValueError(f"decision must be one of {DECISIONS}")
    if decision == "override" and not (message or "").strip():
        raise ValueError("An override needs a message.")
    db = services.db
    row = db.get(launch_id)
    if row["state"] != "awaiting_approval":
        raise StateError("Nothing is waiting for a decision on this launch.")
    pending = _pending(services, launch_id)
    now = clock.utcnow().isoformat()
    db.add_note(launch_id, "decision", {"decision": decision, "by": by, "message": message, "utc": now,
                                        "route": "agent" if pending else "direct"})

    if decision == "reject":
        if pending:
            try:
                services.store.decide(services.mcp, pending[-1]["id"], "reject", by, message)
            except (ApprovalExpired, PcError):
                pass  # the person said no; nothing is written either way
        text = f"Rejected by {by}." + (f" {message}" if message else "")
        db.update(launch_id, state="rejected", note=text)
        return ApplyResult("rejected", text)

    if decision == "override":
        opp = agent_steps.opportunity(services, launch_id)
        plan = agent_steps.build_plan(services, launch_id, opp)
        try:
            if pending:
                turn = services.store.decide(services.mcp, pending[-1]["id"], "override", by, message)
            else:
                turn = services.mcp.send_message([{"type": "text", "text": message}], session_id=row["session_id"],
                                                 catalog=services.settings.catalog)
                if turn.approvals:
                    services.store.add(turn, APP, launch_id, {"launch_id": launch_id})
        except ApprovalExpired as exc:
            return _expired(services, launch_id, exc)
        ids = [a["id"] for a in _pending(services, launch_id)]
        differences = [agent_steps.asdict(d) for r in turn.approvals for d in agent_steps.compare(plan, r.parameters, opp)]
        db.add_note(launch_id, "agent", {"kind": "approval" if turn.approvals else "gaps", "text": turn.text,
                                         "status": turn.status, "session_id": turn.session_id, "approval_ids": ids,
                                         "differences": differences})
        db.update(launch_id, note=None)
        return ApplyResult("awaiting_approval", turn.text)

    # ---- approve
    opp = agent_steps.opportunity(services, launch_id)
    plan = agent_steps.build_plan(services, launch_id, opp)
    db.update(launch_id, approved_by=by, approved_utc=now)
    if pending:
        try:
            turn = services.store.decide(services.mcp, pending[-1]["id"], "approve", by, message)
        except ApprovalExpired as exc:
            return _expired(services, launch_id, exc)
        db.add_note(launch_id, "agent", {"kind": "after_approve", "text": turn.text, "status": turn.status,
                                         "session_id": turn.session_id, "approval_ids": [], "differences": []})
    else:
        if not plan.can_send:
            raise StateError(plan.reason or "There is nothing to change on this record.")
        try:
            selling.update_opportunity(services.settings, row["opportunity_id"], requirements.as_update(plan),
                                       client=services.selling_client)
        except ClientError as exc:
            return _refused(services, launch_id, exc)
    after = agent_steps.opportunity(services, launch_id)
    wrong = _differences(after, row)
    if wrong:
        return _fail(services, launch_id, "The record does not read Launched yet. " + " ".join(wrong))
    launched = clock.utcnow().isoformat()
    db.update(launch_id, state="launched", launched_utc=launched, note=None)
    db.add_note(launch_id, "receipt", {
        "launch_id": launch_id, "opportunity_id": row["opportunity_id"],
        "customer_name": ((after.get("Customer") or {}).get("Account") or {}).get("CompanyName"),
        "customer_account_masked": redact.mask_account(row["customer_account"]), "stack_id": row["stack_id"],
        "region": row["region"], "run_id": row["run_id"], "live_utc": row["live_utc"], "launched_utc": launched,
        "approved_by": by, "route": "agent" if pending else "direct", "evidence_sha256": row["evidence_sha256"],
        "changes": [{**asdict(c), "before": _shown(c.before), "after": _shown(c.after)} for c in plan.changes]})
    return ApplyResult("launched", "The record reads Launched.")


def followups(services: Services, launch_id: str) -> None:
    """Two more questions to the agent after launch, 35 seconds apart. The agent may not change the record here."""
    row = services.db.get(launch_id)
    if row["state"] != "launched":
        raise StateError("The follow up questions come after the deal is Launched.")
    for topic, question in FOLLOWUPS:
        services.sleep(services.followup_gap)
        text = question.format(oid=row["opportunity_id"])
        try:
            turn = services.mcp.send_message([{"type": "text", "text": text}], session_id=row["session_id"],
                                             catalog=services.settings.catalog)
            data = {"topic": topic, "question": text, "text": turn.text, "status": turn.status,
                    "asked_to_write": bool(turn.approvals)}
        except Exception as exc:  # the launch stands whatever happens here
            data = {"topic": topic, "question": text, "error": str(exc)}
        services.db.add_note(launch_id, "followup", data)
