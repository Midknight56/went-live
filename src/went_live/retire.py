"""Retire the Sandbox records a live run made. The Sandbox has no delete, so each record is closed (kit helper).

Only a record whose partner identifier starts with one of our own prefixes is touched. A record of the seed set
(identifier starting `sbw:`) or any other record is left alone."""
from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from botocore.exceptions import ClientError

from pckit import guard, redact, selling, tidy
from pckit.config import Settings

OURS = ("wl-", "wl:")
SEED_PREFIX = "sbw:"


def retire(settings: Settings, ids: Iterable[str], client: Any = None, wait: Callable[[], None] | None = None) -> list[dict]:
    """Close each listed record that Went Live made. Returns one result for each id, in order."""
    guard.check(settings.catalog, write=True)
    results = []
    for oid in ids:
        try:
            record = selling.get_opportunity(settings, oid, client=client)
        except ClientError as exc:
            error = exc.response.get("Error", {})
            results.append({"id": oid, "closed": False, "steps": [],
                            "error": redact.mask_text(f"{error.get('Code', 'Error')}: {error.get('Message', '')}")})
            continue
        identifier = record.get("PartnerOpportunityIdentifier") or ""
        if identifier.startswith(SEED_PREFIX):
            results.append({"id": oid, "closed": False, "steps": [], "skipped": "a record of the seed set"})
        elif not identifier.startswith(OURS):
            results.append({"id": oid, "closed": False, "steps": [], "skipped": "not made by Went Live"})
        else:
            results.extend(tidy.close_many(settings, [record], client=client, wait=wait))
    return results
