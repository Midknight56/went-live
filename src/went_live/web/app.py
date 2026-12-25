"""The pages. Bound to the local machine. A page never writes without a named person."""
from __future__ import annotations

import re
import threading
from pathlib import Path
from urllib.parse import quote, urlsplit

from fastapi import FastAPI, Form, Request
from markupsafe import Markup, escape
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from pckit.errors import PcError

from .. import arc, richtext, agent_steps, apply as apply_mod, card, evidence, intake, runtime, tiers
from pckit import clock
from ..services import Services, StateError

HERE = Path(__file__).parent
DEFAULT_HOSTS = ("127.0.0.1", "localhost")


def money(value) -> str:
    return tiers.money_text(value)


_WHOLE = re.compile(r"\d{4}-\d{2}-\d{2}|\d{4}\u2022+\d{4}")


def keepwhole(text):
    """Escape the text and keep each date and each masked account number on one line."""
    safe = str(escape(text))
    return Markup(_WHOLE.sub(lambda m: '<span class="keep">' + m.group(0) + "</span>", safe))


def create_app(services: Services, port: int = 8767, allowed_hosts: tuple[str, ...] = DEFAULT_HOSTS,
               background: bool = True) -> FastAPI:
    app = FastAPI(title="Went Live", docs_url=None, redoc_url=None, openapi_url=None)
    templates = Jinja2Templates(directory=str(HERE / "templates"))
    templates.env.filters["money"] = money
    templates.env.filters["next_tier_line"] = tiers.next_tier_line
    templates.env.filters["launched_lane_note"] = tiers.launched_lane_note
    templates.env.filters["agent_html"] = richtext.render
    templates.env.filters["keepwhole"] = keepwhole
    templates.env.filters["dotbreak"] = lambda text: Markup(str(escape(text)).replace(".", ".<wbr>"))
    app.mount("/static", StaticFiles(directory=str(HERE / "static")), name="static")
    app.state.services = services
    app.state.threads = []

    @app.middleware("http")
    async def guard(request: Request, call_next):
        host = (request.headers.get("host") or "").rsplit(":", 1)[0] if ":" in (request.headers.get("host") or "") else request.headers.get("host", "")
        if host.strip("[]") not in allowed_hosts:
            return PlainTextResponse("This page answers only on this computer.", status_code=400)
        if request.method == "POST":
            own = f"{request.url.scheme}://{request.headers.get('host')}"
            origin = request.headers.get("origin")
            referer = request.headers.get("referer")
            sent = origin or (f"{urlsplit(referer).scheme}://{urlsplit(referer).netloc}" if referer else None)
            if sent != own:
                return PlainTextResponse("This form must be sent from this page.", status_code=403)
        return await call_next(request)

    def page(request: Request, name: str, status_code: int = 200, **context):
        context.setdefault("error", request.query_params.get("error"))
        context.setdefault("demo", services.demo)
        context.setdefault("showcase", services.showcase)
        context.setdefault("catalog", None if services.showcase else services.settings.catalog)   # a showcase shows no sandbox words
        context.setdefault("read_ok", None)
        context.setdefault("utc_now", clock.utcnow().strftime("%H:%M:%S"))
        response = templates.TemplateResponse(request, name, context, status_code=status_code)
        if services.showcase:   # a record keeps its own name; a showcase shows it without the "(fictional)" mark
            response.body = response.body.replace(b" (fictional)", b"")
            response.headers["content-length"] = str(len(response.body))
        return response

    def not_found(request: Request, what: str):
        return page(request, "error.html", status_code=404, title="Not found",
                    message=f"There is no {what} with that id.")

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request):
        meter, meter_error, drawing = None, None, None
        try:
            meter = tiers.meter(services.settings, client=services.selling_client)
            drawing = arc.drawing(meter.launched, meter.tiers)
        except Exception as exc:
            meter_error = f"Could not read your records: {exc}"
        return page(request, "board.html", title="Launch board", board=card.lanes(services), meter=meter,
                    meter_error=meter_error, arc=drawing, read_ok=meter_error is None)

    @app.get("/about", response_class=HTMLResponse)
    def about(request: Request):
        return page(request, "about.html", title="About")

    @app.get("/launch/{launch_id}", response_class=HTMLResponse)
    def launch(request: Request, launch_id: str):
        try:
            data = card.card(services, launch_id)
        except KeyError:
            return not_found(request, "launch")
        return page(request, "launch.html", title=data["company"], c=data)

    @app.get("/receipt/{launch_id}", response_class=HTMLResponse)
    def receipt(request: Request, launch_id: str):
        try:
            data = card.receipt(services, launch_id)
        except KeyError:
            return not_found(request, "launch")
        if data is None:
            return page(request, "error.html", status_code=404, title="No receipt yet",
                        message="This deal is not Launched yet, so there is no receipt.")
        return page(request, "receipt.html", title="Receipt", r=data, launch_id=launch_id,
                    refresh=data["waiting"])

    def back(launch_id: str, error: str | None = None, to: str = "launch"):
        suffix = f"?error={quote(error)}" if error else ""
        return RedirectResponse(f"/{to}/{launch_id}{suffix}", status_code=303)

    def run_step(launch_id: str, step):
        try:
            return step()
        except KeyError:
            return "missing"
        except (ValueError, StateError, PcError) as exc:
            return back(launch_id, str(exc))

    def start_followups(launch_id: str):
        def work():
            try:
                apply_mod.followups(services, launch_id)
            except Exception:
                pass
        if background:
            thread = threading.Thread(target=work, daemon=True)
            app.state.threads.append(thread)
            thread.start()
        else:
            work()

    def decide(request: Request, launch_id: str, decision: str, approver: str, message: str | None):
        def step():
            result = apply_mod.apply(services, launch_id, decision, approver, message)
            if result.state == "launched":
                start_followups(launch_id)
                return back(launch_id, to="receipt")
            return back(launch_id)
        out = run_step(launch_id, step)
        return not_found(request, "launch") if out == "missing" else out

    @app.post("/launch/{launch_id}/approve")
    def approve(request: Request, launch_id: str, approver: str = Form("")):
        return decide(request, launch_id, "approve", approver, None)

    @app.post("/launch/{launch_id}/reject")
    def reject(request: Request, launch_id: str, approver: str = Form(""), note: str = Form("")):
        return decide(request, launch_id, "reject", approver, note or None)

    @app.post("/launch/{launch_id}/override")
    def override(request: Request, launch_id: str, approver: str = Form(""), message: str = Form("")):
        return decide(request, launch_id, "override", approver, message)

    @app.post("/launch/{launch_id}/propose")
    def propose(request: Request, launch_id: str):
        out = run_step(launch_id, lambda: (agent_steps.propose(services, launch_id), back(launch_id))[1])
        return not_found(request, "launch") if out == "missing" else out

    @app.post("/launch/{launch_id}/record")
    def record(request: Request, launch_id: str):
        def step():
            row = services.db.get(launch_id)
            name = card.card(services, launch_id)["company"]
            evidence.build(services.settings, services.db, launch_id, runtime.role_for(services, row), name,
                           cfn=services.cfn)
            return back(launch_id)
        out = run_step(launch_id, step)
        return not_found(request, "launch") if out == "missing" else out

    return app
