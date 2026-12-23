"""The things the launch steps work with, in one place. Tests and the demo pass fakes in the same slots."""
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pckit.approvals import ApprovalStore
from pckit.config import Settings

from .db import Db

APP = "went-live"


class StateError(Exception):
    """The launch is not in a state where this step makes sense."""

FOLLOWUP_GAP_SECONDS = 35


@dataclass
class Services:
    settings: Settings
    db: Db
    store: ApprovalStore
    mcp: Any                          # pckit McpClient, or a scripted agent in tests and the demo
    selling_client: Any = None        # None means the real Partner Central client
    s3_client: Any = None
    account: str | None = None        # the partner account, for the document upload key
    sleep: Callable[[float], None] = time.sleep
    followup_gap: float = FOLLOWUP_GAP_SECONDS
    cfn: Any = None                   # a CloudFormation client for tests and the demo; None means assume the role
    role_arn_for: Callable[[dict], str] | None = None
    demo: bool = False
    showcase: bool = False            # demo data shown without the (fictional) marks and without the word demo in names
