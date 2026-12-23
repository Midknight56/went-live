"""Everything a page shows about one launch, gathered in one place. Account numbers are masked here."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from pckit import clock, redact, selling

from . import agent_steps, requirements
from .services import APP, Services

STATE_LABELS = {
    "noticed": "Deploy noticed",
    "not_live": "Not live",
    "evidence_ready": "Proof ready",
    "awaiting_approval": "Waiting for your yes",
    "launched": "Launched",
    "rejected": "Rejected",
    "failed": "Needs a look",
}
BOARD_ORDER = ("noticed", "not_live", "evidence_ready", "awaiting_approval", "launched", "rejected", "failed")
FOLLOWUP_TITLES = {"funding": "Funding check", "next_steps": "Next steps"}
FOLLOWUP_WAIT = timedelta(minutes=10)


def pretty_time(text: str | None) -> str | None:
    if not text:
        return None
    return datetime.fromisoformat(text).astimezone(timezone.utc).strftime("%d %b %Y, %H:%M UTC")


def company_names(services: Services) -> dict[str, str]:
    """Opportunity id to company name, from one list call. An error gives an empty map."""
    try:
        return {s["Id"]: ((s.get("Customer") or {}).get("Account") or {}).get("CompanyName") or s["Id"]
                for s in selling.list_opportunities(services.settings, client=services.selling_client)}
    except Exception:
        return {}


def board(services: Services) -> dict:
    names = company_names(services)
    columns = []
    rows = services.db.list()
    for state in BOARD_ORDER:
        tiles = [{"id": r["id"], "name": names.get(r["opportunity_id"], r["opportunity_id"]),
                  "opportunity_id": r["opportunity_id"], "account": redact.mask_account(r["customer_account"]),
                  "stack": r["stack_id"].split("/")[-2] if "/" in r["stack_id"] else r["stack_id"],
                  "when": pretty_time(r["live_utc"] or r["noticed_utc"])} for r in rows if r["state"] == state]
        columns.append({"state": state, "label": STATE_LABELS[state], "tiles": tiles})
    return {"columns": columns, "empty": not rows}


# The board shows three lanes. Each lane holds one or more states; a card shows its own state when the lane holds several.
LANES = (("not_live", "Not live", "amber", ("noticed", "not_live")),
         ("proof_ready", "Proof ready", "amber", ("evidence_ready", "awaiting_approval")),
         ("launched", "Launched", "green", ("launched",)))
ATTENTION = ("attention", "Needs a look", "amber", ("rejected", "failed"))


def lanes(services: Services) -> dict:
    """The board in lanes: Not live, Proof ready, Launched, and a Needs a look lane only when a deal is in it."""
    flat = board(services)
    tiles = {c["state"]: c["tiles"] for c in flat["columns"]}
    out = []
    for key, label, lamp, states in (*LANES, ATTENTION):
        # a card names its own state only when that adds something to the lane's name
        cards = [dict(t, state=state, state_label=STATE_LABELS[state] if STATE_LABELS[state] != label else None)
                 for state in states for t in tiles.get(state, [])]
        if cards or key != "attention":
            out.append({"key": key, "label": label, "lamp": lamp, "tiles": cards, "several": len(states) > 1,
                        "count": f"{len(cards):02d}"})
    return {"lanes": out, "empty": flat["empty"]}


def _evidence_lines(row: dict) -> list[str]:
    path = row.get("evidence_path")
    if path and Path(path).exists():
        return redact.mask_text(Path(path).read_text(encoding="utf-8")).splitlines()
    return []


def card(services: Services, launch_id: str) -> dict:
    row = services.db.get(launch_id)
    data: dict = {"row": row, "state": row["state"], "state_label": STATE_LABELS[row["state"]],
                  "account": redact.mask_account(row["customer_account"]), "live": pretty_time(row["live_utc"]),
                  "launched": pretty_time(row["launched_utc"]), "evidence": _evidence_lines(row),
                  "error": None, "company": row["opportunity_id"], "plan": None, "changes": [], "blockers": [],
                  "agent_text": None, "differences": [], "route": None, "refusal": [], "approval_id": None,
                  "can_decide": False, "can_propose": False, "can_record": False, "note": row["note"]}
    try:
        opp = agent_steps.opportunity(services, launch_id)
    except Exception as exc:  # a read failure is shown, never a blank page
        data["error"] = f"Could not read the opportunity: {redact.mask_text(str(exc))}"
        return data
    plan = agent_steps.build_plan(services, launch_id, opp)
    data["plan"] = plan
    data["company"] = ((opp.get("Customer") or {}).get("Account") or {}).get("CompanyName") or row["opportunity_id"]
    data["aws_stage"] = (opp.get("LifeCycle") or {}).get("Stage")
    data["review_status"] = (opp.get("LifeCycle") or {}).get("ReviewStatus")
    data["reason"] = plan.reason if plan.reason_code == "not_approved" else None
    data["plan_reason"] = plan.reason
    data["changes"] = [{"label": c.label, "path": c.path, "before": redact.mask_text(str(c.before)) if c.before is not None else None,
                        "after": redact.mask_text(str(c.after))} for c in plan.changes]
    data["blockers"] = [{"path": b.path, "text": redact.mask_text(b.text), "locked": b.locked, "allowed": b.allowed} for b in plan.blockers]
    pending = [a for a in services.store.pending(APP) if a["subject"] == launch_id]
    agent_note = services.db.last_note(launch_id, "agent")
    if agent_note:
        data["agent_text"] = redact.mask_text(agent_note.get("text") or "")
    if pending:
        data["route"] = "agent"
        data["approval_id"] = pending[-1]["id"]
        for request in [pending[-1]]:
            payload = request["parameters"].get("payload") if isinstance(request["parameters"].get("payload"), dict) else request["parameters"]
            data["differences"] = [
                {"path": d.path, "label": d.label,
                 "plan": redact.mask_text(str(d.plan_value)) if d.plan_value is not None else None,
                 "agent": redact.mask_text(str(d.agent_value)) if d.agent_value is not None else None}
                for d in agent_steps.compare(plan, {"payload": payload}, opp)]
    elif row["state"] == "awaiting_approval":
        data["route"] = "direct"
    refusal = services.db.last_note(launch_id, "refusal")
    if refusal and row["state"] == "failed":
        data["refusal"] = [{"field": i["field"], "text": redact.mask_text(i["text"])} for i in refusal["items"]]
    data["can_decide"] = row["state"] == "awaiting_approval" and plan.reason is None and (plan.can_send or bool(pending))
    data["can_propose"] = bool(row["evidence_path"]) and row["state"] in agent_steps.PROPOSE_FROM
    data["can_record"] = bool(row["live_utc"]) and row["state"] == "noticed"
    data["note"] = redact.mask_text(row["note"]) if row["note"] else None
    return data


def receipt(services: Services, launch_id: str) -> dict | None:
    row = services.db.get(launch_id)
    if row["state"] != "launched":
        return None
    data = dict(services.db.last_note(launch_id, "receipt") or {})
    data["launched_pretty"] = pretty_time(row["launched_utc"])
    data["live_pretty"] = pretty_time(row["live_utc"])
    follow = {n["data"]["topic"]: n["data"] for n in services.db.notes(launch_id, "followup")}
    data["followups"] = [{"title": FOLLOWUP_TITLES[t], "text": redact.mask_text(follow[t].get("text") or ""),
                          "error": follow[t].get("error"), "asked_to_write": follow[t].get("asked_to_write")}
                         for t in FOLLOWUP_TITLES if t in follow]
    launched = datetime.fromisoformat(row["launched_utc"])
    data["waiting"] = len(follow) < len(FOLLOWUP_TITLES) and clock.utcnow() - launched < FOLLOWUP_WAIT
    return data
