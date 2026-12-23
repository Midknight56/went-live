"""What AWS needs before it accepts stage Launched, and the changes that make it so.

The list of needs lives in `launched-requirements.json`. It is partial: it holds only the refusals the Sandbox
has given so far. A refusal we have not seen is shown as a new need, never as a crash."""
from __future__ import annotations

import copy
import html
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REQUIREMENTS_FILE = Path(__file__).with_name("launched-requirements.json")
NEXT_STEPS_LIMIT = 255


@dataclass
class Change:
    path: str
    label: str
    before: Any
    after: Any


@dataclass
class Blocker:
    path: str
    text: str
    locked: bool = False
    kind: str | None = None
    allowed: list[str] = field(default_factory=list)


@dataclass
class Plan:
    changes: list[Change] = field(default_factory=list)
    blockers: list[Blocker] = field(default_factory=list)
    reason: str | None = None
    already_launched: bool = False
    reason_code: str | None = None      # not_approved or not_live

    @property
    def can_send(self) -> bool:
        return self.reason is None and bool(self.changes)


@dataclass(frozen=True)
class RefusalItem:
    field: str | None
    code: str | None
    text: str


# ---- the file
def load(extra: list[dict] | None = None, path: Path | str = REQUIREMENTS_FILE) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    data["requirements"] = list(data["requirements"]) + list(extra or [])
    return data


# ---- reading refusals
def plain_text(text: str) -> str:
    """Take out tags and entities, and fold white space."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", "", text or ""))).strip()


def explain_refusal(error: Any) -> list[RefusalItem]:
    """The items of a refusal in plain words. Never raises: an odd error gives one item with its text."""
    try:
        response = getattr(error, "response", None) or {}
        items = []
        for entry in response.get("ErrorList") or []:
            items.append(RefusalItem(field=entry.get("FieldName"), code=entry.get("Code"),
                                     text=plain_text(entry.get("Message", ""))))
        if items:
            return items
        message = response.get("Message") or (response.get("Error") or {}).get("Message") or str(error)
        code = (response.get("Error") or {}).get("Code")
        return [RefusalItem(field=None, code=code, text=plain_text(message))]
    except Exception:  # a refusal must never crash the card
        return [RefusalItem(field=None, code=None, text=plain_text(str(error)))]


def path_of(dotted: str) -> str:
    """`project.customerUseCase` becomes `Project.CustomerUseCase`."""
    return ".".join(part[:1].upper() + part[1:] for part in dotted.split("."))


def needs_from_refusal(items: list[RefusalItem], known: dict | None = None) -> list[dict]:
    """New needs the refusal named, in the shape of the requirements file."""
    known_paths = {r["path"] for r in (known or load())["requirements"]}
    found = []
    for item in items:
        if not item.field:
            continue
        path = path_of(item.field)
        if path in known_paths:
            continue
        known_paths.add(path)
        found.append({"id": path.lower().replace(".", "_"), "path": path, "check": "present",
                      "locked_after_approval": False, "code": item.code, "service_text": item.text,
                      "plain": f"AWS also needs {item.field}. It said: {item.text}"})
    return found


# ---- the plan
def _get(data: dict, path: str) -> Any:
    node: Any = data
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def _person(people: list | None, fallback: str) -> str:
    if people:
        first = people[0]
        name = " ".join(p for p in (first.get("FirstName"), first.get("LastName")) if p)
        if name:
            return name
    return fallback


def _live_date(launch: dict):
    return datetime.fromisoformat(launch["live_utc"]).astimezone(timezone.utc).date()


def next_steps(opportunity: dict, launch: dict) -> str:
    live = _live_date(launch)
    review = live + timedelta(days=30)
    contact = _person((opportunity.get("Customer") or {}).get("Contacts"), "the customer contact")
    owner = _person(opportunity.get("OpportunityTeam"), "the opportunity owner")
    text = f"Launched on {live.isoformat()}. Review after 30 days on {review.isoformat()} with {contact}, owner {owner}."
    return text[:NEXT_STEPS_LIMIT]


def _is_missing(opportunity: dict, need: dict) -> bool:
    if need.get("check") == "solution":
        return not _get(opportunity, "RelatedEntityIdentifiers.Solutions")
    value = _get(opportunity, need["path"])
    return value in (None, "", [], {})


def _blocker(need: dict) -> Blocker:
    text = need.get("plain") or need.get("service_text") or f"AWS needs {need['path']}."
    if need.get("agent_lead"):
        text += " The agent says: " + need["agent_lead"]
    locked = bool(need.get("locked_after_approval"))
    if locked:
        text += " This field is locked now that AWS approved the opportunity, so it may need a fix in Partner Central."
    return Blocker(path=need["path"], text=text, locked=locked, kind=need.get("kind"),
                   allowed=list(need.get("allowed_values") or []))


def plan(opportunity: dict, launch: dict, requirements: dict | None = None) -> Plan:
    """The changes that move the opportunity to Launched, and the needs we cannot fill ourselves."""
    status = (opportunity.get("LifeCycle") or {}).get("ReviewStatus")
    if not launch.get("live_utc"):
        return Plan(reason="The stack is not live, so there is nothing to send.", reason_code="not_live")
    if status != "Approved":
        return Plan(reason=f"AWS must approve this opportunity first. Its review status is {status or 'not set'}.",
                    reason_code="not_approved")
    wanted = [
        ("LifeCycle.Stage", "Stage", "Launched"),
        ("LifeCycle.TargetCloseDate", "Close date", _live_date(launch).isoformat()),
        ("Customer.Account.AwsAccountId", "Customer AWS account", launch["customer_account"]),
        ("LifeCycle.NextSteps", "Next steps", next_steps(opportunity, launch)),
    ]
    changes = []
    for path, label, after in wanted:
        before = _get(opportunity, path)
        if before != after:
            changes.append(Change(path=path, label=label, before=before, after=after))
    data = requirements if requirements is not None else load()
    blockers = [_blocker(n) for n in data["requirements"] if _is_missing(opportunity, n)]
    stage = _get(opportunity, "LifeCycle.Stage")
    return Plan(changes=changes, blockers=blockers, already_launched=(stage == "Launched" and not changes))


def as_update(plan_: Plan) -> dict:
    """The changes as the nested dict `selling.update_opportunity` merges into the record."""
    nested: dict = {}
    for change in plan_.changes:
        node = nested
        *parents, leaf = change.path.split(".")
        for part in parents:
            node = node.setdefault(part, {})
        node[leaf] = copy.deepcopy(change.after)
    return nested
