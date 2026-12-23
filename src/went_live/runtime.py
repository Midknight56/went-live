"""Build the working set for the real Sandbox, or for the demo."""
from __future__ import annotations

from pckit.approvals import ApprovalStore
from pckit.config import Settings, load_settings
from pckit.mcp_client import McpClient

from . import demo_deploy
from .db import Db
from .services import Services

PRODUCT = "Went Live"


def settings_from_env() -> Settings:
    return load_settings(PRODUCT)


def real_services(settings: Settings) -> Services:
    return Services(settings=settings, db=Db(settings.data_dir), store=ApprovalStore(settings.data_dir),
                    mcp=McpClient(settings), role_arn_for=lambda row: demo_deploy.role_arn(row["customer_account"]))


def role_for(services: Services, row: dict) -> str:
    if services.role_arn_for:
        return services.role_arn_for(row)
    return demo_deploy.role_arn(row["customer_account"])
