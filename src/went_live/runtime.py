"""Build the working set for the real Sandbox, or for the demo."""
from __future__ import annotations

import dataclasses
import os
from collections.abc import Mapping
from pathlib import Path

from pckit.approvals import ApprovalStore
from pckit.config import Settings, load_settings
from pckit.mcp_client import McpClient

from . import demo_deploy
from .db import Db
from .services import Services

PRODUCT = "Went Live"


KEY_ENV = "PCKIT_KEY_FILE"
KEY_MISSING = (f"There is no key file. Set the environment variable {KEY_ENV} to the path of the Partner Central Sandbox key file "
               "(the file is never read from any other place), or add --demo to try the pages on made up data.")


def key_file(env: Mapping[str, str] | None = None) -> Path | None:
    """The key file comes only from the environment variable. No usual place is looked at."""
    value = (os.environ if env is None else env).get(KEY_ENV)
    return Path(value) if value else None


def settings_from_env(env: Mapping[str, str] | None = None) -> Settings:
    return dataclasses.replace(load_settings(PRODUCT, env), key_file=key_file(env))


def need_key(settings: Settings) -> None:
    """Stop with words, before any call, when a command that talks to AWS has no key file."""
    if settings.key_file is None:
        raise ValueError(KEY_MISSING)


def real_services(settings: Settings) -> Services:
    return Services(settings=settings, db=Db(settings.data_dir), store=ApprovalStore(settings.data_dir),
                    mcp=McpClient(settings), role_arn_for=lambda row: demo_deploy.role_arn(row["customer_account"]))


def role_for(services: Services, row: dict) -> str:
    if services.role_arn_for:
        return services.role_arn_for(row)
    return demo_deploy.role_arn(row["customer_account"])
