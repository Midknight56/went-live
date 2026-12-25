"""Build the try-it folder: a recorded walk through of Went Live as static pages. A judge opens try-it/index.html with no
login, no AWS account and no network. Every page is saved from the running app (the real templates, the real styles).

Usage: python tools/build_try_it.py <folder>

The agent's answer is not made by this tool. Step 6 shows, as text, the card of a real run on another deal, recorded in our
own AWS account and written out in docs/recorded/real-run-2026-12-22.json (the picture of it is docs/pictures/real-agent-card.png).
The saved pages of the deal that the walk follows leave out the agent's text block, so the only agent words in the walk are the
recorded real ones, on step 6, and the page says so."""
from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape
from starlette.testclient import TestClient

from pckit import config

from went_live import agent_steps, apply as apply_mod, demo, richtext
from went_live.web.app import keepwhole
from went_live.web.app import create_app

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "src" / "went_live" / "web" / "static"
RECORDED = ROOT / "docs" / "recorded" / "real-run-2026-12-22.json"
TEMPLATES = ROOT / "src" / "went_live" / "web" / "templates"
WALK_JS = ROOT / "tools" / "walk.js"
# the only places a saved page may link to: AWS pages and our own public repository
OUTSIDE = ("https://aws.amazon.com/", "https://docs.aws.amazon.com/", "https://github.com/Midknight56/went-live")
HOST = "http://127.0.0.1:8767"

STEPS = [
    ("index.html", "The launch board", "A deploy finished and a customer's stack is live. The deal waits under Proof ready. Open it. "
     "The meter counts 2 deals launched earlier."),
    ("card.html", "The card", "The card holds the proof of go live and every field before and after. Ask the AWS agent."),
    ("decide.html", "Your decision", "The agent has read the proof and asks for your yes. Type your name and press Approve."),
    ("receipt.html", "The receipt", "Went Live wrote the change and read the deal back. The receipt carries the stamp."),
    ("board-after.html", "The board after", "The deal sits under Launched and the tier meter counts it. "
     "3 launched now: the 2 earlier ones and this one."),
    ("agent.html", "A real answer from the agent", "One real answer from AWS's agent, from our run on 23 Dec 2026 (UTC), about another deal. "
     "It says what is still missing."),
    ("about.html", "About this walk through", "What this is."),
]
NAMES = [s[0] for s in STEPS]


def outside_link(match) -> str:
    """A link to a named outside place opens in a new tab. Any other link becomes plain text."""
    url = match.group(2)
    if not url.startswith(OUTSIDE):
        return match.group(4)
    return f'<a href="{url}" target="_blank" rel="noopener noreferrer">{match.group(4)}</a>'


AGENT_BOX = ('<section class="panel" aria-labelledby="agent-title" data-testid="agent-placeholder"><h2 id="agent-title">What the agent said</h2>'
             '<p>In the app the AWS agent\'s answer stands here. This walk writes no words in the agent\'s name. '
             'A real answer, about another deal, is on <a href="agent.html" data-testid="to-step-6">step 6</a>.</p></section>')
ONCE = "In the app you can press Ask the AWS agent here. Nothing is sent to it before AWS approves the deal."
AFTER_APPROVAL = 3            # steps 4 and on (index 3): the receipt, the board after, the agent's answer, About


def clean(html: str, keep_agent: bool = False, agent_box: str = "") -> str:
    html = html.replace('href="/static/', 'href="static/').replace('src="/static/', 'src="static/')
    html = re.sub(r'<meta http-equiv="refresh"[^>]*>', "", html)
    html = re.sub(r'<a ([^>]*)href="(https?://[^"]*)"([^>]*)>(.*?)</a>', outside_link, html, flags=re.S)   # only named places stay links
    for label in (() if keep_agent else ("agent-title", "f-title")):                                 # the agent's text blocks
        html = re.sub(r'<section[^>]*aria-labelledby="%s".*?</section>' % label, (agent_box if label == "agent-title" else "").replace("\\", "\\\\"), html, flags=re.S)
    return html


def tile_links(html: str, hero_id: str, target: str, others: dict[str, str]) -> str:
    """The hero's tile opens the next step. Each other deal's tile opens its own saved page, so no tile does nothing."""
    def one(match):
        whole = match.group(0)
        if f"/launch/{hero_id}" in match.group(1):
            return re.sub(r'href="[^"]*"', f'href="{target}"', whole, count=1)
        for launch_id, page in others.items():
            if f"/launch/{launch_id}" in match.group(1):
                return re.sub(r'href="[^"]*"', f'href="{page}"', whole, count=1)
        raise AssertionError(match.group(1))
    return re.sub(r'(<a class="tile"[^>]*>).*?</a>', one, html, flags=re.S)


def side_page(html: str, company: str, board: str) -> str:
    """The saved card of a deal the walk does not follow. One banner and one button, and no dead control."""
    unapproved = "AWS has not approved this deal" in html
    html = re.sub(r'<form[^>]*action="/launch/[^"]*/propose".*?</form>',
                  f'<p class="muted" data-testid="ask-note">{ONCE if unapproved else "In the app you ask the AWS agent here."}</p>', html, flags=re.S)
    if unapproved:                  # the same thing was said twice, in two boxes: it is said once, in the box where the button stands
        html = html.replace('<p class="muted">Nothing can be sent until AWS approves it.</p>', "")
    html = html.replace('<a href="/">Launch board</a>', f'<a href="{board}">Launch board</a>')
    bar = ('<nav class="walk" aria-label="Recorded walk through" data-testid="walk"><span class="step">' + str(escape(company)) + '</span>'
           '<span class="walk-line">This walk goes on with Harbour Loom Foods. In the app every deal opens like this one.</span>'
           f'<a class="btn primary" href="{board}" data-testid="back-to-board">Back to the board</a></nav>\n')
    return html.replace('<main class="page">', '<main class="page">\n' + bar, 1)


def chrome(html: str):
    """The part of a saved page before and after the main area, so a new page can use the same header and footer."""
    head, rest = html.split('<main class="page">', 1)
    body, tail = rest.split("</main>", 1)
    return head + '<main class="page">', tail


def walk_bar(index: int) -> str:
    name, title, line = STEPS[index]
    prev_link = f'<a class="btn" href="{NAMES[index - 1]}">Back</a>' if index else ""
    if name == "decide.html":       # no Next here: the only way on is the Approve button, and it needs a name
        next_link = '<a class="btn primary" href="#decide-title" data-testid="go-decision">Go to your decision</a>'
    elif index < len(STEPS) - 1:
        next_link = f'<a class="btn primary" href="{NAMES[index + 1]}" data-testid="next">Next</a>'
    else:
        next_link = '<a class="btn primary" href="index.html" data-testid="next">Start again</a>'
    return (f'<nav class="walk" aria-label="Recorded walk through" data-testid="walk"><span class="step">Step {index + 1} of {len(STEPS)}: '
            f'{title}</span><span class="walk-line">{line}</span>{prev_link}{next_link}</nav>\n')


def add_bar(html: str, index: int) -> str:
    return html.replace('<main class="page">', '<main class="page">\n' + walk_bar(index), 1)


def with_script(html: str) -> str:
    if "walk.js" in html:
        return html
    return html.replace("</body>", '<script src="walk.js"></script>\n</body>', 1)


def recorded_card(head: str, tail: str) -> str:
    """The card of the recorded real run, drawn by the app's own card template from docs/recorded/real-run-2026-12-22.json."""
    data = json.loads(RECORDED.read_text(encoding="utf-8"))
    env = Environment(loader=FileSystemLoader(str(TEMPLATES)), autoescape=select_autoescape(["html"]))
    env.filters["agent_html"] = richtext.render
    env.filters["keepwhole"] = keepwhole
    env.filters["dotbreak"] = lambda text: Markup(str(escape(text)).replace(".", ".<wbr>"))
    card = {"row": {"id": "recorded", "opportunity_id": data["opportunity_id"]}, "company": data["company"], "account": data["account"],
            "state": data["state"], "state_label": "Recorded run", "error": None, "note": None, "reason": None,
            "evidence": data["evidence"], "plan": True, "changes": data["changes"], "differences": [], "blockers": data["blockers"],
            "agent_text": data["agent_text"], "refusal": [], "live": None, "can_record": False, "can_propose": False,
            "can_decide": False, "route": None}
    html = env.get_template("launch.html").render(c=card, title=data["company"], error=None, demo=True, showcase=True, catalog=None,
                                                  read_ok=None, utc_now="00:00:00", refresh=False)
    html = re.sub(r"<aside>.*?</aside>", "", html, flags=re.S)       # the right column of the real card is not part of the answer
    html = clean(html, keep_agent=True)       # these are the recorded real words of the agent, and the page says so
    main = html.split('<main class="page">', 1)[1].split("</main>", 1)[0]
    main = main.replace('<a href="/">Launch board</a>', '<a href="board-after.html">Launch board</a>')
    head = re.sub(r"<title>.*?</title>", f"<title>{escape(data['company'])} · Went Live</title>", head, count=1)
    return head + main + "</main>" + tail


def build(dest: Path) -> list[str]:
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    shutil.copytree(STATIC, dest / "static")
    css = dest / "static" / "app.css"
    css.write_text(css.read_text(encoding="utf-8").replace('url("/static/', 'url("'), encoding="utf-8")      # fonts next to the style file
    shutil.copy(WALK_JS, dest / "walk.js")
    settings = config.Settings(key_file=None, profile=None, data_dir=Path(tempfile.mkdtemp()), source_product="Went Live")
    svc = demo.build(settings, session_gap=0, showcase=True)
    client = TestClient(create_app(svc, background=False), base_url=HOST)
    names = {s["Id"]: s["Customer"]["Account"]["CompanyName"] for s in svc.selling_client.list_opportunities(Catalog="Sandbox")["OpportunitySummaries"]}
    hero = next(r for r in svc.db.list() if names[r["opportunity_id"]].startswith("Harbour"))
    hid = hero["id"]
    pages: dict[str, str] = {}
    rest = [r for r in svc.db.list() if r["id"] != hid]
    from_start = {r["id"]: f"card-{r['opportunity_id']}.html" for r in rest}                 # opened from step 1
    from_after = {r["id"]: f"card-after-{r['opportunity_id']}.html" for r in rest}           # opened from step 5: back goes to the board after

    pages["index.html"] = tile_links(clean(client.get("/").text), hid, "card.html", from_start)
    card = clean(client.get(f"/launch/{hid}").text)
    card = re.sub(r'<form[^>]*action="/launch/[^"]*/propose".*?</form>',
                  '<a class="btn primary" href="decide.html" data-testid="propose">Ask the AWS agent</a>', card, flags=re.S)
    pages["card.html"] = card.replace('href="/"', 'href="index.html"')

    agent_steps.propose(svc, hid)
    # what the app itself says when Approve is pressed with an empty name: the page stays and shows this banner
    refused = client.post(f"/launch/{hid}/approve", data={"approver": " "}, headers={"Origin": HOST}, follow_redirects=True).text
    own = re.search(r'<div class="banner error" role="alert" data-testid="error">(.*?)</div>', refused, flags=re.S)
    assert own, "the app shows no message for an empty name"
    decide = clean(client.get(f"/launch/{hid}").text, agent_box=AGENT_BOX)
    decide = re.sub(r'<form[^>]*data-testid="decide-form".*?</form>',
                    '<div class="inline-decide" data-testid="decide-form"><label for="approver">Your name</label>'
                    '<input id="approver" name="approver" value="" placeholder="Your name" autocomplete="name">'
                    f'<div class="banner error" role="alert" data-testid="name-needed" hidden>{own.group(1)}</div>'
                    '<div class="actions"><a class="btn primary" href="receipt.html" data-testid="approve" data-walk="approve">Approve</a></div></div>',
                    decide, flags=re.S)
    pages["decide.html"] = with_script(decide.replace('href="/"', 'href="index.html"'))

    apply_mod.apply(svc, hid, "approve", "Dana Reyes", None)
    receipt = clean(client.get(f"/receipt/{hid}").text)
    receipt = receipt.replace(f'href="/launch/{hid}"', 'href="card.html"')                       # "The card" is step 2
    receipt = re.sub(r'(<dt>Approved by</dt><dd)>([^<]*)</dd>', r'\1 data-testid="approved-by">\2</dd>', receipt)
    pages["receipt.html"] = with_script(receipt)
    pages["board-after.html"] = tile_links(clean(client.get("/").text), hid, "receipt.html", from_after)

    # the agent page: the card of the recorded real run, as text, through the app's own template and the same header and footer
    head, tail = chrome(pages["card.html"])
    pages["agent.html"] = recorded_card(head, tail)

    about = (head + '\n<h1>About this walk through</h1>\n<section class="panel" data-testid="about"><h2>What this is</h2>'
             '<p>This is a recorded walk through of Went Live. The pages were saved from the running app. The customer names are invented. '
             'Step 6 is different: it shows, as text, the real AWS agent\'s answer from a real run on another deal, recorded on 23 Dec 2026 (UTC) '
             'in our own AWS account.</p>'
             '<p>The full app is in <a href="https://github.com/Midknight56/went-live" target="_blank" rel="noopener noreferrer">the repository</a>. '
             'It watches a customer\'s stack, writes the proof, asks the agent, and moves a deal to Launched '
             'only after a named person says yes.</p>'
             '</section>\n</main>' + tail)
    pages["about.html"] = re.sub(r"<title>.*?</title>", "<title>About this walk · Went Live</title>", about, count=1)

    for i, name in enumerate(NAMES):
        board = "board-after.html" if i >= AFTER_APPROVAL else "index.html"       # from the approval on, the board is the one with the deal launched
        html = pages[name]
        html = html.replace('href="/about"', 'href="about.html"').replace('<a class="brand" href="/">', f'<a class="brand" href="{board}">')
        html = html.replace('href="/"', f'href="{board}"').replace(" data-clock>", ">")
        html = html.replace('<a class="brand" href="index.html">', f'<a class="brand" href="{board}">')      # the head of step 6 and About was saved before the approval        # the clock stands where the page was saved
        html = with_script(add_bar(html, i))          # every page notes its own name, so About can send the reader back to it
        (dest / name).write_text(html, encoding="utf-8")
    for r in rest:                  # the cards of the other deals, saved from the app at the state the walk starts with
        saved = clean(client.get(f"/launch/{r['id']}").text)
        for files, board in ((from_start, "index.html"), (from_after, "board-after.html")):
            html = side_page(saved, names[r["opportunity_id"]], board)
            html = html.replace('href="/about"', 'href="about.html"').replace('<a class="brand" href="/">', f'<a class="brand" href="{board}">')
            html = html.replace('href="/"', f'href="{board}"')
            html = re.sub(r"<title>.*?</title>", f"<title>{escape(names[r['opportunity_id']])} · Went Live</title>", html, count=1)
            html = html.replace(" data-clock>", ">")
            (dest / files[r["id"]]).write_text(with_script(html), encoding="utf-8")
    return NAMES


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "try-it")
    print("built", ", ".join(build(out)), "in", out.resolve())
