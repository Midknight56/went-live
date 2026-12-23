"""Build the try-it folder: a recorded walk through of Went Live as static pages. A judge opens try-it/index.html with no
login, no AWS account and no network. Every page is saved from the running app (the real templates, the real styles).

Usage: python tools/build_try_it.py <folder>

The agent's answer is not drawn by this tool. Step 3 shows a picture of the real agent's answer, recorded from a real run in
our own AWS account and shown exactly as recorded (docs/pictures/real-agent-card.png). The saved pages leave out the text
block of the agent's words, so the only agent words in the walk are the recorded real ones."""
from __future__ import annotations

import re
import shutil
import sys
import tempfile
from pathlib import Path

from starlette.testclient import TestClient

from pckit import config

from went_live import agent_steps, apply as apply_mod, demo
from went_live.web.app import create_app

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "src" / "went_live" / "web" / "static"
RECORDED = ROOT / "docs" / "pictures" / "real-agent-card.png"
HOST = "http://127.0.0.1:8767"

STEPS = [
    ("index.html", "The launch board", "A deploy finished and a customer's stack is live. The deal waits under Proof ready. Open it."),
    ("card.html", "The card", "The card holds the proof of go live and every field before and after. Ask the AWS agent."),
    ("agent.html", "The agent's answer", "The agent's answer from a real run, shown as recorded. Go on to the decision."),
    ("decide.html", "Your decision", "Nothing is written until a named person says yes. Press Approve."),
    ("receipt.html", "The receipt", "Went Live wrote the change and read the deal back. The receipt carries the stamp."),
    ("board-after.html", "The board after", "The deal sits under Launched and the tier meter counts it."),
    ("about.html", "About this walk through", "What this is."),
]
NAMES = [s[0] for s in STEPS]


def clean(html: str) -> str:
    html = html.replace('href="/static/', 'href="static/').replace('src="/static/', 'src="static/')
    html = re.sub(r'<meta http-equiv="refresh"[^>]*>', "", html)
    html = re.sub(r'<a [^>]*href="https?://[^"]*"[^>]*>(.*?)</a>', r"\1", html, flags=re.S)       # no link leaves the folder
    for label in ("agent-title", "f-title"):                                                         # the agent's text blocks
        html = re.sub(r'<section[^>]*aria-labelledby="%s".*?</section>' % label, "", html, flags=re.S)
    return html


def tile_links(html: str, hero_id: str, target: str) -> str:
    """The hero's tile opens the next page. Every other tile stops being a link, so no control is dead."""
    def one(match):
        whole = match.group(0)
        if f"/launch/{hero_id}" in match.group(1):
            return re.sub(r'href="[^"]*"', f'href="{target}"', whole, count=1)
        return re.sub(r' href="[^"]*"', "", whole.replace("<a ", "<div ", 1)[:-4] + "</div>", count=1)
    return re.sub(r'(<a class="tile"[^>]*>).*?</a>', one, html, flags=re.S)


def chrome(html: str):
    """The part of a saved page before and after the main area, so a new page can use the same header and footer."""
    head, rest = html.split('<main class="page">', 1)
    body, tail = rest.split("</main>", 1)
    return head + '<main class="page">', tail


def walk_bar(index: int) -> str:
    name, title, line = STEPS[index]
    prev_link = f'<a class="btn" href="{NAMES[index - 1]}">Back</a>' if index else ""
    next_link = f'<a class="btn primary" href="{NAMES[index + 1]}" data-testid="next">Next</a>' if index < len(STEPS) - 1 else \
        '<a class="btn primary" href="index.html" data-testid="next">Start again</a>'
    return (f'<nav class="walk" aria-label="Recorded walk through" data-testid="walk"><span class="step">Step {index + 1} of {len(STEPS)}: '
            f'{title}</span><span class="walk-line">{line}</span>{prev_link}{next_link}</nav>\n')


def add_bar(html: str, index: int) -> str:
    return html.replace('<main class="page">', '<main class="page">\n' + walk_bar(index), 1)


def build(dest: Path) -> list[str]:
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    (dest / "pictures").mkdir(parents=True)
    shutil.copytree(STATIC, dest / "static")
    css = dest / "static" / "app.css"
    css.write_text(css.read_text(encoding="utf-8").replace('url("/static/', 'url("'), encoding="utf-8")      # fonts next to the style file
    shutil.copy(RECORDED, dest / "pictures" / "real-agent-card.png")
    settings = config.Settings(key_file=None, profile=None, data_dir=Path(tempfile.mkdtemp()), source_product="Went Live")
    svc = demo.build(settings, session_gap=0, showcase=True)
    client = TestClient(create_app(svc, background=False), base_url=HOST)
    names = {s["Id"]: s["Customer"]["Account"]["CompanyName"] for s in svc.selling_client.list_opportunities(Catalog="Sandbox")["OpportunitySummaries"]}
    hero = next(r for r in svc.db.list() if names[r["opportunity_id"]].startswith("Harbour"))
    hid = hero["id"]
    pages: dict[str, str] = {}

    pages["index.html"] = tile_links(clean(client.get("/").text), hid, "card.html")
    card = clean(client.get(f"/launch/{hid}").text)
    card = re.sub(r'<form[^>]*action="/launch/[^"]*/propose".*?</form>',
                  '<a class="btn primary" href="agent.html" data-testid="propose">Ask the AWS agent</a>', card, flags=re.S)
    pages["card.html"] = card.replace('href="/"', 'href="index.html"')

    agent_steps.propose(svc, hid)
    decide = clean(client.get(f"/launch/{hid}").text)
    decide = re.sub(r'<form[^>]*data-testid="decide-form".*?</form>',
                    '<div class="inline-decide" data-testid="decide-form"><label for="approver">Your name</label>'
                    '<input id="approver" name="approver" value="Dana Reyes" autocomplete="name" readonly>'
                    '<div class="actions"><a class="btn primary" href="receipt.html" data-testid="approve">Approve</a></div></div>',
                    decide, flags=re.S)
    pages["decide.html"] = decide.replace('href="/"', 'href="index.html"')

    apply_mod.apply(svc, hid, "approve", "Dana Reyes", None)
    receipt = clean(client.get(f"/receipt/{hid}").text)
    pages["receipt.html"] = receipt.replace('href="/"', 'href="board-after.html"').replace(f'href="/launch/{hid}"', 'href="decide.html"')
    pages["board-after.html"] = tile_links(clean(client.get("/").text), hid, "receipt.html")

    # the agent page: the recorded picture, shown whole and as recorded, inside the same header and footer
    head, tail = chrome(pages["card.html"])
    pages["agent.html"] = (head + '\n<h1>The agent\'s answer</h1>\n<figure class="recorded" data-testid="recorded">'
                           '<img src="pictures/real-agent-card.png" width="930" height="2005" '
                           'alt="The card as it looked after the AWS agent answered, recorded from a real run">'
                           '<figcaption>The whole card, recorded from a real run on 22 Dec 2026 in our own AWS account. '
                           'The agent\'s words are shown exactly as recorded.</figcaption></figure>\n</main>' + tail)

    about = (head + '\n<h1>About this walk through</h1>\n<section class="panel" data-testid="about"><h2>What this is</h2>'
             '<p>This is a recorded walk through of Went Live. The pages were saved from the running app. The customer names are invented. '
             'Step 3 is a picture of the real AWS agent\'s answer, recorded on 22 Dec 2026 in our own AWS account.</p>'
             '<p>The full app is in the repository. It watches a customer\'s stack, writes the proof, asks the agent, and writes to AWS Partner Central '
             'only after a named person says yes.</p>'
             '<p><a class="btn" href="index.html">Back to the start</a></p></section>\n</main>' + tail)
    pages["about.html"] = about

    for i, name in enumerate(NAMES):
        html = pages[name]
        html = html.replace('href="/about"', 'href="about.html"').replace('<a class="brand" href="/">', '<a class="brand" href="index.html">')
        html = html.replace('href="/"', 'href="index.html"')
        html = add_bar(html, i)
        (dest / name).write_text(html, encoding="utf-8")
    return NAMES


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "try-it")
    print("built", ", ".join(build(out)), "in", out.resolve())
