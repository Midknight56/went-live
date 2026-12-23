"""Deploy and remove the small customer stack in a customer account, as the demo deploy role.

Never run live by the tests. They use botocore's Stubber."""
from __future__ import annotations

import re
import sys
from pathlib import Path

from botocore.exceptions import ClientError

from pckit.config import Settings

from . import roles

REGION = "us-east-2"
ROLE_NAME = "WentLiveDemoDeployer"
STACK_PREFIX = "wentlive-"
TEMPLATE = Path(__file__).resolve().parents[2] / "demo" / "customer-stack.yaml"
VERSION = re.compile(r"[0-9A-Za-z][0-9A-Za-z.\-]{0,31}")


def role_arn(account: str, role_name: str = ROLE_NAME) -> str:
    if not re.fullmatch(r"[0-9]{12}", account or ""):
        raise ValueError("The account must be 12 digits.")
    return f"arn:aws:iam::{account}:role/{role_name}"


def stack_name(customer: str) -> str:
    if (customer or "").upper() not in ("A", "B"):
        raise ValueError("The customer is A or B.")
    return STACK_PREFIX + customer.lower()


def _client(settings: Settings, account: str, cfn):
    return cfn if cfn is not None else roles.cloudformation(settings, role_arn(account), REGION)


def deploy(settings: Settings, customer: str, version: str, account: str, template_path: Path | str | None = None,
           cfn=None) -> dict:
    """Create the stack, or update it when it exists. Returns the stack id and what was done."""
    name = stack_name(customer)
    if not VERSION.fullmatch(version or ""):
        raise ValueError("The version may hold letters, digits, dots and dashes only.")
    cfn = _client(settings, account, cfn)
    body = Path(template_path or TEMPLATE).read_text(encoding="utf-8")
    params = [{"ParameterKey": "ReleaseVersion", "ParameterValue": version}]
    try:
        cfn.describe_stacks(StackName=name)
        exists = True
    except ClientError as exc:
        if "does not exist" not in str(exc):
            raise
        exists = False
    action = "update" if exists else "create"
    try:
        if exists:
            cfn.update_stack(StackName=name, TemplateBody=body, Parameters=params)
        else:
            cfn.create_stack(StackName=name, TemplateBody=body, Parameters=params)
    except ClientError as exc:
        if "No updates are to be performed" not in str(exc):
            raise
        action = "none"
    stack = cfn.describe_stacks(StackName=name)["Stacks"][0]
    return {"action": action, "stack_name": name, "stack_id": stack["StackId"], "region": REGION}


def teardown(settings: Settings, customer: str, account: str, cfn=None) -> None:
    cfn = _client(settings, account, cfn)
    cfn.delete_stack(StackName=stack_name(customer))


def main(argv: list[str] | None = None) -> int:
    """`python -m went_live.demo_deploy deploy|teardown --customer A --account <12 digits> [--version 1.0.0]`"""
    import argparse
    import json

    from pckit.config import load_settings

    parser = argparse.ArgumentParser(prog="demo_deploy")
    parser.add_argument("action", choices=("deploy", "teardown"))
    parser.add_argument("--customer", required=True)
    parser.add_argument("--account", required=True)
    parser.add_argument("--version", default="1.0.0")
    args = parser.parse_args(argv)
    settings = load_settings("Went Live")
    if args.action == "deploy":
        print(json.dumps(deploy(settings, args.customer, args.version, args.account)))
    else:
        teardown(settings, args.customer, args.account)
        print(json.dumps({"action": "teardown", "stack_name": stack_name(args.customer)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
