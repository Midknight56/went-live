"""Take one picture of every page and state at 1440 wide and at phone size (390 wide). The main screen also at 1920x1080, from the running demo.

Usage: python tools/shots.py <output folder> [--plain]
The pictures are taken with the showcase switch on (names without the "(fictional)" mark, stacks named wentlive-a to
wentlive-d). `--plain` leaves the switch off, which is also what a build without the switch does."""
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

from pckit import config
from pckit.fake import client_error
from went_live import agent_steps, apply as apply_mod, demo, intake
from went_live.web.app import create_app

SIZES = {"1440x900": (1440, 900), "phone-390x844": (390, 844)}
MAIN_SIZES = {"1920x1080": (1920, 1080), "phone-390x844": (390, 844)}


def serve(svc):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(svc, port=port), host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.1)
    return server, f"http://127.0.0.1:{port}"


def build(showcase: bool):
    data = Path(tempfile.mkdtemp())
    settings = config.Settings(key_file=None, profile=None, data_dir=data, source_product="Went Live")
    try:
        return demo.build(settings, session_gap=0, showcase=showcase), settings
    except TypeError:            # an older build has no showcase switch
        return demo.build(settings, session_gap=0), settings


def main_screen(out: Path, showcase: bool) -> None:
    """The main screen as the concept shows it: one deal launched, two proof ready, one not live. Nothing else."""
    svc, _ = build(showcase)
    harbour = next(r for r in svc.db.list() if svc.selling_client.get_opportunity(
        Catalog="Sandbox", Identifier=r["opportunity_id"])["Customer"]["Account"]["CompanyName"].startswith("Harbour"))
    agent_steps.propose(svc, harbour["id"])
    apply_mod.apply(svc, harbour["id"], "approve", "Dana Reyes", None)
    server, base = serve(svc)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--mute-audio"])
        for size, (w, h) in MAIN_SIZES.items():
            ctx = browser.new_context(viewport={"width": w, "height": h})
            page = ctx.new_page()
            page.goto(base + "/")
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(out / f"0-main-{size}.png"), full_page=size.startswith("phone"))
            ctx.close()
        browser.close()
    server.should_exit = True


def main(out: Path, showcase: bool = True) -> None:
    out.mkdir(parents=True, exist_ok=True)
    main_screen(out, showcase)
    svc, settings = build(showcase)
    server, base = serve(svc)
    mark = "" if showcase else " (fictional)"

    def row(word):
        names = {s["Id"]: s["Customer"]["Account"]["CompanyName"]
                 for s in svc.selling_client.list_opportunities(Catalog="Sandbox")["OpportunitySummaries"]}
        return next(r for r in svc.db.list() if word in names[r["opportunity_id"]])

    harbour, pine, bright, north = row("Harbour"), row("Pinecrest"), row("Brightwater"), row("Northgate")
    # one more deal, for the rejected card
    lakeside_oid = demo.add_deal(svc, f"Lakeside Bakery Group{mark}", contact=("Priya", "Nair"))
    lakeside = svc.db.get(intake.notify(svc.db, lakeside_oid, "314159265358", "wentlive-e" if showcase else "wentlive-demo-e", "us-east-2", "run-77"))
    svc.cfn.add("wentlive-e" if showcase else "wentlive-demo-e", "CREATE_COMPLETE", __import__("pckit.clock", fromlist=["x"]).utcnow())
    intake.watch_stack(svc.settings, svc.db, lakeside["id"], "demo", cfn=svc.cfn, sleep=lambda s: None)
    from went_live import evidence
    evidence.build(svc.settings, svc.db, lakeside["id"], "demo", f"Lakeside Bakery Group{mark}", cfn=svc.cfn)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--mute-audio"])

        def snap(name, path, size, act=None):
            w, h = SIZES[size]
            ctx = browser.new_context(viewport={"width": w, "height": h})
            page = ctx.new_page()
            page.goto(base + path)
            if act:
                act(page)
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(out / f"{name}-{size}.png"), full_page=True)
            ctx.close()

        for size in SIZES:
            snap("1-board", "/", size)
            snap("2-card-proof-ready", f"/launch/{harbour['id']}", size)
            snap("4-card-not-live", f"/launch/{pine['id']}", size)
            snap("5-card-not-approved", f"/launch/{bright['id']}", size)
            snap("7-not-found", "/launch/wl-nope", size)
            snap("10-about", "/about", size)
            snap("12-bad-name", f"/launch/{harbour['id']}?error=Say%20who%20decided.", size)
        # rejected: Lakeside goes to the agent and the person says no
        agent_steps.propose(svc, lakeside["id"])
        apply_mod.apply(svc, lakeside["id"], "reject", "Dana Reyes", "Not yet")
        for size in SIZES:
            snap("13-card-rejected", f"/launch/{lakeside['id']}", size)
        # a refusal from AWS: the update is refused and the card says what AWS named
        original = svc.selling_client.update_opportunity
        svc.selling_client.update_opportunity = lambda **kw: (_ for _ in ()).throw(client_error(
            "ValidationException", "x", "UpdateOpportunity", reason="BUSINESS_VALIDATION_FAILED",
            error_list=[{"FieldName": "relatedEntityIdentifiers.solutions", "Code": "BUSINESS_VALIDATION_EXCEPTION",
                         "Message": 'Specify a valid solution. See https://partnercentral.awspartner.com/partnercentral2/s/offeringlistview and https://docs.aws.amazon.com/partner-central/latest/builder-guide/creating-a-solution.html for more.'}]))
        svc.db.update(north["id"], state="awaiting_approval")
        try:
            apply_mod.apply(svc, north["id"], "approve", "Dana Reyes", None)
        except Exception:
            pass
        for size in SIZES:
            snap("11-card-refusal", f"/launch/{north['id']}", size)
        svc.selling_client.update_opportunity = original
        svc.db.update(north["id"], state="evidence_ready", note=None)
        # the agent has proposed: the card with the decision form
        ctx = browser.new_context(viewport={"width": 1920, "height": 1080})
        page = ctx.new_page()
        page.goto(base + f"/launch/{harbour['id']}")
        page.get_by_test_id("propose").click()
        page.get_by_test_id("decide-form").wait_for()
        for size in SIZES:
            snap("3-card-waiting-for-yes", f"/launch/{harbour['id']}", size)
        page.fill("#approver", "Dana Reyes")
        page.get_by_test_id("approve").click()
        page.get_by_test_id("stamp").wait_for()
        time.sleep(1)
        for size in SIZES:
            snap("6-receipt", f"/receipt/{harbour['id']}", size)
            snap("8-card-launched", f"/launch/{harbour['id']}", size)
            snap("9-board-after", "/", size)
        ctx.close()
        # the meter cannot be read: the board still loads
        broken = svc.selling_client.list_opportunities
        svc.selling_client.list_opportunities = lambda **kw: (_ for _ in ()).throw(client_error("AccessDeniedException", "No access.", "ListOpportunities"))
        for size in SIZES:
            snap("14-board-read-error", "/", size)
        svc.selling_client.list_opportunities = broken
        browser.close()
    server.should_exit = True
    # the empty board, from a fresh world with no launches
    from pckit.approvals import ApprovalStore
    from pckit.fake import FakePartnerCentral
    from went_live.db import Db
    from went_live.services import Services
    data = Path(tempfile.mkdtemp())
    empty_settings = config.Settings(key_file=None, profile=None, data_dir=data, source_product="Went Live")
    fake = FakePartnerCentral(clock=__import__("pckit.clock", fromlist=["x"]).utcnow)
    extra = {"showcase": showcase} if "showcase" in Services.__dataclass_fields__ else {}   # an older build has no switch
    empty = Services(settings=empty_settings, db=Db(data), store=ApprovalStore(data), mcp=None,
                     selling_client=fake.client("partnercentral-selling"), demo=True, **extra)
    server2, base2 = serve(empty)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--mute-audio"])
        for size, (w, h) in SIZES.items():
            ctx = browser.new_context(viewport={"width": w, "height": h})
            page = ctx.new_page()
            page.goto(base2 + "/")
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(out / f"15-board-empty-{size}.png"), full_page=True)
            ctx.close()
        browser.close()
    server2.should_exit = True
    print("pictures:", len(list(out.glob("*.png"))), "in", out)


if __name__ == "__main__":
    main(Path(sys.argv[1]), showcase="--plain" not in sys.argv)
