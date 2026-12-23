"""Make the gallery pictures (1500 x 1000, 3 to 2) that come from the app and its recorded real card.
Pictures 01 and 13 are stills of the film and are kept as files. Usage: python tools/make_gallery.py"""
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
        for key, name in (("02-board", "index.html"), ("03-card", "card.html"), ("08-decision", "decide.html"),
                          ("09-receipt", "receipt.html"), ("10-board-after", "board-after.html")):
            page.goto((folder / name).as_uri())
            page.add_style_tag(content=".walk { display: none }")
            page.wait_for_timeout(300)
            shot = Path(tempfile.mkdtemp()) / "s.png"
            page.screenshot(path=str(shot), clip={"x": 0, "y": 0, "width": 1440, "height": 960})
            out[key] = Image.open(shot).convert("RGB").resize(SIZE, Image.LANCZOS)
        browser.close()
    return out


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
    folder = Path(tempfile.mkdtemp()) / "try-it"
    build_try_it.build(folder)
    pictures = shots_from_try_it(folder)
    real = Image.open(PICTURES / "real-agent-card.png").convert("RGB")           # recorded from a real run, cut into three parts
    for key, y in (("04-real-proof", 0), ("06-real-changes", 600), ("05-real-agent-answer", 1250)):
        pictures[key] = real.crop((0, y, real.width, y + 620)).resize(SIZE, Image.LANCZOS)
    refusal = PICTURES / "aws-refusal.png"
    if refusal.exists():
        pictures["07-aws-refusal"] = on_ground(Image.open(refusal).convert("RGB"), width=1440)
    pictures["11-architecture"] = on_ground(Image.open(PICTURES / "architecture.png").convert("RGB"), width=1440, height=900)
    pictures["12-flow"] = on_ground(Image.open(PICTURES / "flow.png").convert("RGB"), width=1440, height=940)
    for key, image in pictures.items():
        image.save(OUT / f"{key}.png", optimize=True)
    print("made", len(pictures), "pictures in", OUT)


if __name__ == "__main__":
    main()
