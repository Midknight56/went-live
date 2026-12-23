"""Ask the Partner Central agent to move a deal to Launched. The agent proposes, a person decides."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path

from pckit import clock, documents, selling
from pckit.agent_reply import AgentTurn

from . import requirements
from .requirements import Plan
from .services import APP, Services, StateError

PROPOSE_FROM = ("evidence_ready", "awaiting_approval", "failed", "rejected")
SKIP_PATHS = ("Identifier", "Catalog", "LastModifiedDate")


@dataclass
class Difference:
    path: str
    label: str
    plan_value: object
    agent_value: object


@dataclass
class Proposal:
    kind: str                      # approval, gaps, blocked or error
    plan: Plan
    text: str = ""
    differences: list[Difference] = field(default_factory=list)
    approval_ids: list[str] = field(default_factory=list)
    session_id: str | None = None


# ---- helpers shared with apply
def opportunity(services: Services, launch_id: str) -> dict:
    row = services.db.get(launch_id)
    return selling.get_opportunity(services.settings, row["opportunity_id"], client=services.selling_client)


def learned_needs(services: Services, launch_id: str) -> list[dict]:
    return [n["data"] for n in services.db.notes(launch_id, "need")]


def build_plan(services: Services, launch_id: str, opp: dict) -> Plan:
    row = services.db.get(launch_id)
    return requirements.plan(opp, row, requirements.load(extra=learned_needs(services, launch_id)))


def current_plan(services: Services, launch_id: str) -> Plan:
    return build_plan(services, launch_id, opportunity(services, launch_id))


def _get(data, path: str):
    node = data
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def _leaves(data: dict, prefix: str = ""):
    for key, value in data.items():
        path = f"{prefix}{key}"
        if isinstance(value, dict):
            yield from _leaves(value, path + ".")
        else:
            yield path, value


def compare(plan: Plan, params: dict, opp: dict | None = None) -> list[Difference]:
    """Where the agent's change and our plan disagree. Both sides are kept so the card can show them."""
    payload = params.get("payload") if isinstance(params.get("payload"), dict) else params
    found, planned = [], set()
    for change in plan.changes:
        planned.add(change.path)
        value = _get(payload, change.path)
        if value != change.after:
            found.append(Difference(change.path, change.label, change.after, value))
    for path, value in _leaves(payload):
        if path in planned or path in SKIP_PATHS:
            continue
        if opp is not None and _get(opp, path) == value:
            continue
        found.append(Difference(path, path, None, value))
    return found


def take_turn(services: Services, launch_id: str, turn: AgentTurn, plan: Plan, opp: dict) -> Proposal:
    """Store what the agent said. An approval request waits for a person; it is never approved here."""
    db = services.db
    differences: list[Difference] = []
    approval_ids: list[str] = []
    if turn.status == "error":
        db.update(launch_id, state="failed", session_id=turn.session_id,
                  note="The agent reported an error. " + (turn.text or "No text came with it."))
        kind = "error"
    elif turn.approvals:
        approval_ids = services.store.add(turn, APP, launch_id, {"launch_id": launch_id})
        differences = [d for request in turn.approvals for d in compare(plan, request.parameters, opp)]
        db.update(launch_id, state="awaiting_approval", session_id=turn.session_id, note=None)
        kind = "approval"
    else:
        db.update(launch_id, session_id=turn.session_id, note=None,
                  **({"state": "awaiting_approval"} if plan.can_send else {}))
        kind = "gaps"
    db.add_note(launch_id, "agent", {"kind": kind, "text": turn.text, "status": turn.status,
                                     "session_id": turn.session_id, "approval_ids": approval_ids,
                                     "differences": [asdict(d) for d in differences]})
    return Proposal(kind=kind, plan=plan, text=turn.text, differences=differences, approval_ids=approval_ids,
                    session_id=turn.session_id)


def _record_blocks(services: Services, launch_id: str, evidence: Path, intro: str) -> list[dict]:
    """The question, and the record as a document. If the upload fails, the same words go as text."""
    blocks: list[dict] = [{"type": "text", "text": intro}]
    try:
        uri = documents.upload(services.settings, evidence, client=services.s3_client, account=services.account)
        blocks.append(documents.document_block(evidence.name, uri))
    except Exception:
        blocks.append({"type": "text", "text": evidence.read_text(encoding="utf-8")})
    return documents.limit(blocks)


def propose(services: Services, launch_id: str) -> Proposal:
    """Open a new agent session with the record, and ask it to progress the deal to Launched."""
    db = services.db
    row = db.get(launch_id)
    if not row["evidence_path"] or row["state"] not in PROPOSE_FROM:
        raise StateError("There is no record of the go live yet. Build the record first.")
    opp = opportunity(services, launch_id)
    plan = build_plan(services, launch_id, opp)
    if plan.reason:
        db.add_note(launch_id, "agent", {"kind": "blocked", "text": plan.reason, "status": None,
                                         "session_id": None, "approval_ids": [], "differences": []})
        return Proposal(kind="blocked", plan=plan, text=plan.reason)
    live = row["live_utc"][:10]
    intro = (f"Please progress opportunity {row['opportunity_id']} to the Launched stage. The customer's stack went live "
             f"on {live} (UTC). The attached record is the proof. Tell me which stage needs are met and which are not. "
             "Do not change the opportunity until I approve.")
    blocks = _record_blocks(services, launch_id, Path(row["evidence_path"]), intro)
    turn = services.mcp.send_message(blocks, catalog=services.settings.catalog)
    return take_turn(services, launch_id, turn, plan, opp)
