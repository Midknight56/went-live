"""The `wentlive` command."""
from __future__ import annotations

import argparse
import json
import sys

from pckit import selling
from pckit.errors import PcError
from pckit.redact import mask_account, mask_text

from . import agent_steps, apply as apply_mod, evidence, intake, requirements, runtime, tiers
from .services import Services, StateError


def _customer_name(services: Services, row: dict) -> str:
    try:
        opp = agent_steps.opportunity(services, row["id"])
        return ((opp.get("Customer") or {}).get("Account") or {}).get("CompanyName") or row["opportunity_id"]
    except Exception:
        return row["opportunity_id"]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="wentlive", description="Mark a deal Launched when the customer goes live, after one yes.")
    sub = p.add_subparsers(dest="command", required=True)
    n = sub.add_parser("notify", help="record that a deploy happened")
    n.add_argument("--opportunity", required=True)
    n.add_argument("--account", required=True, help="the customer's 12 digit AWS account")
    n.add_argument("--stack", required=True)
    n.add_argument("--region", required=True)
    n.add_argument("--run-id", default="")
    n.add_argument("--source", default="pipeline")
    w = sub.add_parser("watch-stack", help="wait until the stack is live or failed")
    w.add_argument("launch_id")
    w.add_argument("--role-arn")
    w.add_argument("--poll", type=float, default=15)
    w.add_argument("--max-seconds", type=float, default=1800)
    e = sub.add_parser("evidence", help="write the record of the go live")
    e.add_argument("launch_id")
    e.add_argument("--role-arn")
    e.add_argument("--customer-name")
    sub.add_parser("propose", help="ask the AWS agent to progress the deal").add_argument("launch_id")
    for name in ("approve", "reject", "override"):
        d = sub.add_parser(name, help=f"{name} what is waiting")
        d.add_argument("launch_id")
        d.add_argument("--by", required=True, help="the name of the person who decides")
        d.add_argument("--message")
        if name == "approve":
            d.add_argument("--no-followups", action="store_true")
    sub.add_parser("meter", help="show the tier meter")
    sub.add_parser("status", help="list the launches")
    s = sub.add_parser("serve", help="open the pages")
    s.add_argument("--port", type=int, default=8767)
    s.add_argument("--demo", action="store_true", help="use made up data and a stand in for AWS")
    s.add_argument("--showcase", action="store_true", help="with --demo: show the same customers without the (fictional) marks")
    return p


NO_KEY = ("notify", "status")        # these two only use the local record


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = runtime.settings_from_env()
    try:
        if args.command == "serve":
            return _serve(args, settings)
        if args.command not in NO_KEY:
            runtime.need_key(settings)
        services = runtime.real_services(settings)
        return _run(args, services)
    except (ValueError, StateError, PcError, KeyError) as exc:
        print(f"Stopped: {mask_text(str(exc))}", file=sys.stderr)
        return 2


def _run(args, services: Services) -> int:
    db = services.db
    if args.command == "notify":
        print(intake.notify(db, args.opportunity, args.account, args.stack, args.region, args.run_id, args.source))
    elif args.command == "watch-stack":
        row = db.get(args.launch_id)
        role = args.role_arn or runtime.role_for(services, row)
        print(intake.watch_stack(services.settings, db, args.launch_id, role, args.poll, args.max_seconds, cfn=services.cfn))
    elif args.command == "evidence":
        row = db.get(args.launch_id)
        role = args.role_arn or runtime.role_for(services, row)
        name = args.customer_name or _customer_name(services, row)
        print(evidence.build(services.settings, db, args.launch_id, role, name, cfn=services.cfn))
    elif args.command == "propose":
        result = agent_steps.propose(services, args.launch_id)
        print(result.kind)
        print(mask_text(result.text or ""))
        for d in result.differences:
            print(f"Difference at {d.path}: our plan {d.plan_value!r}, the agent {d.agent_value!r}")
    elif args.command in ("approve", "reject", "override"):
        result = apply_mod.apply(services, args.launch_id, args.command, args.by, args.message)
        print(result.state, mask_text(result.detail))
        if args.command == "approve" and result.state == "launched" and not args.no_followups:
            apply_mod.followups(services, args.launch_id)
            for note in db.notes(args.launch_id, "followup"):
                print(f"[Written by the AWS agent. Check it.] {mask_text(str(note['data'].get('text') or note['data'].get('error')))}")
    elif args.command == "meter":
        m = tiers.meter(services.settings, client=services.selling_client)
        print(f"Launched in the last 365 days: {m.launched}. Monthly USD spend: {m.mrr_usd}.")
        if m.next_tier:
            print(f"Next tier {m.next_tier['name']}: {m.next_tier['launched_gap']} more launched, {m.next_tier['mrr_gap']} more a month.")
        print(f"{m.note} Source {m.source}, read {m.read_on}.")
    elif args.command == "status":
        rows = db.list()
        if not rows:
            print("No launches yet.")
        for r in rows:
            print(f"{r['id']}  {r['state']:<18} {r['opportunity_id']}  {mask_account(r['customer_account'])}  {r['stack_id']}")
    return 0


def _serve(args, settings) -> int:
    import uvicorn

    from .web.app import create_app

    if args.showcase and not args.demo:
        print("Stopped: --showcase needs --demo.", file=sys.stderr)
        return 2
    if args.demo:
        import shutil
        from pckit import config

        demo_dir = settings.data_dir / "demo"
        shutil.rmtree(demo_dir, ignore_errors=True)
        settings = config.Settings(key_file=None, profile=None, data_dir=demo_dir, source_product=settings.source_product)
        demo_dir.mkdir(parents=True, exist_ok=True)
        from . import demo
        services = demo.build(settings, showcase=args.showcase)
    else:
        runtime.need_key(settings)
        services = runtime.real_services(settings)
    uvicorn.run(create_app(services, port=args.port), host="127.0.0.1", port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
