"""Make the gallery pictures (1500 x 1000, 3 to 2) that come from the app and its recorded real card.
Pictures 01 and 13 are stills of the film and are kept as files. Usage: python tools/make_gallery.py [08-decision | 02-board]"""
import shutil
import sys
import tempfile
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
OUT = ROOT / "docs" / "pictures" / "gallery"
PICTURES = ROOT / "docs" / "pictures"
GROUND = (6, 11, 22)
SIZE = (1500, 1000)


def shots_from_try_it(folder: Path) -> dict[str, Image.Image]:
    out = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--mute-audio"])
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        for key, name in (("02-board", "index.html"), ("03-card", "card.html"),
                          ("09-receipt", "receipt.html"), ("10-board-after", "board-after.html")):
            page.goto((folder / name).as_uri())
            page.add_style_tag(content=".walk { display: none }")
            page.wait_for_timeout(300)
            shot = Path(tempfile.mkdtemp()) / "s.png"
            page.screenshot(path=str(shot), clip={"x": 0, "y": 0, "width": 1440, "height": 960})
            out[key] = Image.open(shot).convert("RGB").resize(SIZE, Image.LANCZOS)
        browser.close()
    return out


def decision_from_app() -> Image.Image:
    """The decision box of the card as the running app draws it: the name typed, the note box and all three buttons.
    The page is saved from the app (same templates, same styles) and the agent's text block is left out, as in the walk."""
    import re
    from starlette.testclient import TestClient
    from pckit import config
    from went_live import agent_steps, demo
    from went_live.web.app import create_app
    import build_try_it as bt
    folder = Path(tempfile.mkdtemp())
    shutil.copytree(bt.STATIC, folder / "static")
    css = folder / "static" / "app.css"
    css.write_text(css.read_text(encoding="utf-8").replace('url("/static/', 'url("'), encoding="utf-8")
    settings = config.Settings(key_file=None, profile=None, data_dir=Path(tempfile.mkdtemp()), source_product="Went Live")
    svc = demo.build(settings, session_gap=0, showcase=True)
    client = TestClient(create_app(svc, background=False), base_url=bt.HOST)
    names = {s["Id"]: s["Customer"]["Account"]["CompanyName"] for s in svc.selling_client.list_opportunities(Catalog="Sandbox")["OpportunitySummaries"]}
    hid = next(r for r in svc.db.list() if names[r["opportunity_id"]].startswith("Harbour"))["id"]
    agent_steps.propose(svc, hid)
    html = bt.clean(client.get(f"/launch/{hid}").text)
    assert 'data-testid="decide-form"' in html and "The deal is not changed until you say yes." in html
    (folder / "decision.html").write_text(html, encoding="utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--mute-audio"])
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        page.goto((folder / "decision.html").as_uri())
        page.fill("#approver", "Dana Reyes")
        page.wait_for_timeout(300)
        shot = folder / "s.png"
        page.screenshot(path=str(shot), clip={"x": 0, "y": 0, "width": 1440, "height": 960})
        browser.close()
    return Image.open(shot).convert("RGB").resize(SIZE, Image.LANCZOS)


def on_ground(image: Image.Image, width: int | None = None, height: int | None = None) -> Image.Image:
    """The picture whole, centred on the theme's ground, never cut."""
    canvas = Image.new("RGB", SIZE, GROUND)
    scale = min((width or SIZE[0]) / image.width, (height or SIZE[1]) / image.height)
    scaled = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
    canvas.paste(scaled, ((SIZE[0] - scaled.width) // 2, (SIZE[1] - scaled.height) // 2))
    return canvas


def main():
    import build_try_it
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:] == ["08-decision"]:              # only this picture: the others stay as they are
        decision_from_app().save(OUT / "08-decision.png", optimize=True)
        print("made 08-decision in", OUT)
        return
    folder = Path(tempfile.mkdtemp()) / "try-it"
    build_try_it.build(folder)
    pictures = shots_from_try_it(folder)
    if sys.argv[1:] == ["02-board"]:                 # only the board before the launch: the others stay as they are
        pictures["02-board"].save(OUT / "02-board.png", optimize=True)
        print("made 02-board in", OUT)
        return
    pictures["08-decision"] = decision_from_app()
    real = Image.open(PICTURES / "real-agent-card.png").convert("RGB")           # recorded from a real run, cut into three parts
    for key, y in (("04-real-proof", 0), ("06-real-changes", 600), ("05-real-agent-answer", 1250)):
        pictures[key] = real.crop((0, y, real.width, y + 620)).resize(SIZE, Image.LANCZOS)
    refusal = PICTURES / "aws-refusal.png"
    if refusal.exists():
        pictures["07-aws-refusal"] = on_ground(Image.open(refusal).convert("RGB"), width=1440)
    pictures["11-architecture"] = Image.open(PICTURES / "architecture.png").convert("RGB").resize(SIZE, Image.LANCZOS)      # drawn at 1500 x 1000, shown whole
    pictures["12-flow"] = Image.open(PICTURES / "flow.png").convert("RGB").resize(SIZE, Image.LANCZOS)                 # drawn at 1500 x 1000, shown whole
    for key, image in pictures.items():
        image.save(OUT / f"{key}.png", optimize=True)
    print("made", len(pictures), "pictures in", OUT)


if __name__ == "__main__":
    main()
