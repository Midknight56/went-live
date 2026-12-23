"""Pictures of the real mode: the board, a card with the real agent answer and AWS's real refusal for the Launched step.
At most 3 agent messages (this run sends 1). With --real-stack the record comes from a real customer stack (wentlive-a)
that is deleted at the end. Every call to AWS is counted and the table is printed at the end.
Usage: python tools/live_shots.py <output folder> [--real-stack]"""
import collections
import socket
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

from pckit import clock, config, selling
from pckit.approvals import ApprovalStore
from pckit.mcp_client import McpClient

from went_live import demo, demo_deploy, evidence, intake, retire, roles
from went_live.db import Db
from went_live.services import Services
from went_live.web.app import create_app

CALLS: collections.Counter = collections.Counter()


def count_calls() -> None:
    """Count every AWS call made by this process, by service and operation."""
    import botocore.client
    original = botocore.client.BaseClient._make_api_call

    def counted_call(self, operation_name, api_params):
        CALLS[f"{self.meta.service_model.service_name}.{operation_name}"] += 1
        return original(self, operation_name, api_params)

    botocore.client.BaseClient._make_api_call = counted_call


SIZES = {"1440x900": (1440, 900), "phone-390x844": (390, 844)}
# A picture of the real stack is a crop, never a retouch. The stack name (wentlive-a) is shown whole.
# Only these words keep a part of the page out of a picture.
BANNED = ("demo", "sandbox", "(fictional)")


def crop(page, first, last, path):
    """Save the page region from the top of `first` to the bottom of `last` (two locators, `first` above `last`).
    Fails, and saves nothing, if any banned word shows inside that region."""
    a, b = page.locator(first).first.bounding_box(), page.locator(last).first.bounding_box()
    scroll = page.evaluate("({x: scrollX, y: scrollY})")
    pad = 16
    top, bottom = max(0, a["y"] + scroll["y"] - pad), b["y"] + b["height"] + scroll["y"] + pad
    left, right = max(0, min(a["x"], b["x"]) + scroll["x"] - pad), max(a["x"] + a["width"], b["x"] + b["width"]) + scroll["x"] + pad
    hits = page.evaluate("""([top, bottom, left, right, banned]) => {
      const out = [], walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      let n;
      while ((n = walker.nextNode())) {
        const text = n.data.toLowerCase();
        if (!banned.some(w => text.includes(w)) || !n.parentElement || n.parentElement.offsetParent === null) continue;
        const r = document.createRange(); r.selectNodeContents(n);
        for (const q of r.getClientRects()) {
          const y = q.top + scrollY, x = q.left + scrollX;
          if (y < bottom && y + q.height > top && x < right && x + q.width > left) out.push({ text: n.data.trim().slice(0, 40), top: y, bottom: y + q.height });
        }
      }
      return out; }""", [top, bottom, left, right, list(BANNED)])
    if hits:
        # a banned word inside the region: keep the larger clean part, above the first one or below the last one
        # (a crop, never a retouch)
        above = (top, min(h["top"] for h in hits) - 8)
        below = (max(h["bottom"] for h in hits) + 8, bottom)
        kept = max((above, below), key=lambda part: part[1] - part[0])
        print("crop keeps the part", "above" if kept is above else "below", "a banned word:", [h["text"] for h in hits][:2])
        if kept[1] - kept[0] < 150:
            raise RuntimeError(f"A banned word is inside the crop and little is left: {[h['text'] for h in hits]}")
        top, bottom = kept
    page.screenshot(path=str(path), full_page=True, clip={"x": left, "y": top, "width": right - left, "height": bottom - top})


def whole(page, path):
    """Save the whole page, edge to edge, and stop if a banned word shows anywhere on it."""
    words = page.evaluate("""(banned) => document.body.innerText.toLowerCase()""", list(BANNED))
    found = [w for w in BANNED if w in words]
    if found:
        raise RuntimeError(f"A banned word is on the page, no picture saved: {found}")
    page.screenshot(path=str(path), full_page=True)


def main(out: Path, real_stack: bool = False) -> int:
    count_calls()
    made: list[str] = []
    holder: dict = {}
    try:
        return run(out, real_stack, made, holder)
    finally:
        if real_stack and holder.get("account"):
            try:
                demo_deploy.teardown(holder["settings"], "A", holder["account"])   # harmless if it is already gone
            except Exception as exc:
                print("teardown in finally:", str(exc)[:100])
        if made:
            for r in retire.retire(holder["settings"], made, wait=lambda: time.sleep(1)):
                print("Retired", r["id"], "closed:", r["closed"], r.get("error") or r.get("skipped") or "")


def run(out: Path, real_stack: bool, made: list, holder: dict) -> int:
    if not config.DEFAULT_KEY_FILE.exists():
        print("No key file.")
        return 0
    out.mkdir(parents=True, exist_ok=True)
    data = Path(tempfile.mkdtemp())
    settings = config.Settings(key_file=config.DEFAULT_KEY_FILE, profile=None, data_dir=data, source_product="Went Live")
    holder["settings"] = settings
    cfn = demo.DemoCloudFormation()
    account, prefix = "123456789012", "live"
    if real_stack:
        import json
        env = json.loads((config.DEFAULT_KEY_FILE.parent / "aws-pc-sandbox-env.local.json").read_text(encoding="utf-8"))
        account, prefix, cfn = env["PCKIT_PROBE_CUSTOMER_ACCOUNT"], "live-real", None   # never printed
        holder["account"] = account
    sent = {"n": 0}
    mcp = McpClient(settings)
    real_send = mcp.send_message

    def counted(*a, **k):
        if sent["n"] >= 3:
            raise RuntimeError("stop at 3 agent messages")
        sent["n"] += 1
        return real_send(*a, **k)

    mcp.send_message = counted
    svc = Services(settings=settings, db=Db(data), store=ApprovalStore(data), mcp=mcp, cfn=cfn, showcase=True)
    company = "Live Card Orchard (fictional)"
    body = demo._body(company, "Prospect", "1200.00", ("Sam", "Rivera"))
    body["PartnerOpportunityIdentifier"] = "wl-live-" + uuid.uuid4().hex[:8]
    oid = selling.create_opportunity(settings, body)["Id"]
    made.append(oid)
    selling.submit_co_sell(settings, oid)
    selling.play_aws_review(settings, oid, "Approved")
    team = selling.get_opportunity(settings, oid).get("OpportunityTeam") or []
    names = [(t.get("FirstName", "") + " " + t.get("LastName", "")).strip() for t in team]
    if not names or not all(n.endswith("(fictional)") for n in names):
        # the service gave the partner record's own contact: no picture may show that name
        print("STOP: the opportunity team is not the invented one. No pictures taken. Team size:", len(names))
        if real_stack:
            return 2
        return 2
    if real_stack:
        info = demo_deploy.deploy(settings, "A", "1.0.0", account)
        print("deploy:", info["action"], info["stack_name"], info["region"])
        lid = intake.notify(svc.db, oid, account, info["stack_id"], info["region"], "live-real-run")
        print("watch:", intake.watch_stack(settings, svc.db, lid, demo_deploy.role_arn(account), poll_seconds=10))
        print("evidence:", evidence.build(settings, svc.db, lid, demo_deploy.role_arn(account), company).name)
        print("live time:", svc.db.get(lid)["live_utc"])
    else:
        cfn.add("wentlive-live-card", "CREATE_COMPLETE", clock.utcnow())
        lid = intake.notify(svc.db, oid, account, "wentlive-live-card", "us-east-2", "live-card-run")
        intake.watch_stack(settings, svc.db, lid, "stand-in", cfn=cfn, sleep=lambda s: None)
        evidence.build(settings, svc.db, lid, "stand-in", company, cfn=cfn)

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(svc, port=port), host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.1)
    base = f"http://127.0.0.1:{port}"
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--mute-audio"])
        pages = {}
        for size, (w, h) in SIZES.items():
            ctx = browser.new_context(viewport={"width": w, "height": h})
            pages[size] = (ctx, ctx.new_page())
        ctx, page = pages["1440x900"]
        for size, (c, pg) in pages.items():
            pg.goto(base + "/")
            pg.get_by_test_id("tile").first.wait_for(timeout=15000)
            whole(pg, out / f"{prefix}-1-board-{size}.png")
        page.goto(base + f"/launch/{lid}")
        try:
            page.get_by_test_id("propose").wait_for(timeout=15000)
        except Exception:
            print("PAGE TEXT:", page.locator("body").inner_text()[:600])
            raise
        page.get_by_test_id("propose").click(no_wait_after=True)
        page.get_by_test_id("agent-text").wait_for(timeout=120000)
        for size, (c, pg) in pages.items():
            pg.goto(base + f"/launch/{lid}")
            if pg.locator('[data-testid="agent-text"] summary').count():
                pg.locator('[data-testid="agent-text"] summary').first.click()   # show the whole answer
            crop(pg, "h1", 'section:has([data-testid="agent-text"])', out / f"{prefix}-2-card-agent-answer-{size}.png")
        page.fill("#approver", "Dana Reyes")
        page.get_by_test_id("approve").click(no_wait_after=True)
        page.get_by_test_id("refusal").wait_for(timeout=120000)
        for size, (c, pg) in pages.items():
            pg.goto(base + f"/launch/{lid}")
            crop(pg, "h1", '[data-testid="failed"]', out / f"{prefix}-3-card-aws-refusal-{size}.png")
        browser.close()
    server.should_exit = True
    if real_stack:
        demo_deploy.teardown(settings, "A", account)
        import time as t
        for _ in range(30):
            try:
                st = roles.cloudformation(settings, demo_deploy.role_arn(account), "us-east-2").describe_stacks(StackName=demo_deploy.stack_name("A"))["Stacks"][0]["StackStatus"]
                print("teardown status:", st)
                t.sleep(10)
            except Exception as exc:
                print("after delete, describe_stacks says:", str(exc)[:120])
                break
    print("agent messages sent:", sent["n"], "of 3; pictures:", len(list(out.glob("live-*.png"))))
    print("AWS calls by this run:", sum(CALLS.values()))
    for name, n in sorted(CALLS.items()):
        print("  ", name, n)
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), "--real-stack" in sys.argv))
