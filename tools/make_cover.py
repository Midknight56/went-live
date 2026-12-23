"""Make the cover picture: 1500 x 1000 (3 to 2), from the app's own look and its own screen.
Usage: python tools/make_cover.py [out.png]   (needs the try-it folder: python tools/build_try_it.py try-it)"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FONTS = (ROOT / "src" / "went_live" / "web" / "static" / "fonts").as_uri()

HTML = """<!doctype html><meta charset="utf-8"><style>
@font-face {{ font-family: "Barlow Condensed"; font-weight: 700; src: url("{fonts}/barlow-condensed-latin-700-normal.woff2"); }}
@font-face {{ font-family: "Barlow"; font-weight: 600; src: url("{fonts}/barlow-latin-600-normal.woff2"); }}
@font-face {{ font-family: "IBM Plex Mono"; font-weight: 600; src: url("{fonts}/ibm-plex-mono-latin-600-normal.woff2"); }}
:root {{ --ground: #060b16; --panel: #0e1829; --text: #e8eef8; --green: #35e58c; --amber: #ffb42e; --steel: #8fb4ff; }}
html, body {{ margin: 0; width: 1500px; height: 1000px; background: var(--ground); overflow: hidden; }}
.stage {{ position: relative; width: 1500px; height: 1000px; background:
  radial-gradient(900px 500px at 78% -10%, rgba(143,180,255,.16), transparent 70%),
  radial-gradient(700px 420px at 10% 60%, rgba(53,229,140,.10), transparent 70%), var(--ground); }}
.grid {{ position: absolute; inset: 0; background-image: linear-gradient(rgba(143,180,255,.05) 1px, transparent 1px), linear-gradient(90deg, rgba(143,180,255,.05) 1px, transparent 1px); background-size: 48px 48px; }}
.mark {{ position: absolute; left: 70px; top: 56px; width: 120px; height: 66px; }}
.kicker {{ position: absolute; left: 70px; top: 150px; font: 600 26px "IBM Plex Mono"; letter-spacing: .22em; color: var(--green); }}
h1 {{ position: absolute; left: 66px; top: 178px; margin: 0; font: 700 210px/1 "Barlow Condensed"; color: var(--text); text-transform: uppercase; }}
.line {{ position: absolute; left: 70px; top: 398px; font: 600 50px/1.15 "Barlow"; color: var(--text); }}
.line b {{ color: var(--green); font-weight: 600; }}
.shot {{ position: absolute; left: 70px; top: 520px; width: 1360px; height: 520px; border: 3px solid rgba(143,180,255,.35); border-radius: 22px 22px 0 0; overflow: hidden; box-shadow: 0 -10px 70px rgba(0,0,0,.6), 0 0 0 1px rgba(0,0,0,.4); background: var(--panel); }}
.shot img {{ display: block; width: 1360px; margin-top: -70px; }}
</style><div class="stage"><div class="grid"></div>
<svg class="mark" viewBox="0 0 120 66"><path d="M10 60 A50 50 0 0 1 110 60" fill="none" stroke="#8fb4ff" stroke-opacity=".45" stroke-width="9" stroke-linecap="round"/>
<path d="M10 60 A50 50 0 0 1 66 11" fill="none" stroke="#35e58c" stroke-width="9" stroke-linecap="round"/><circle cx="66" cy="11" r="9" fill="#35e58c"/></svg>
<div class="kicker">FOR PARTNER MANAGERS</div><h1>Went Live</h1>
<div class="line">A live stack becomes a <b>Launched</b> deal, after one yes.</div>
<div class="shot"><img src="{shot}"></div></div>"""


def make(out: Path, folder: Path = ROOT / "try-it") -> Path:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--mute-audio"])
        page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        page.goto((folder / "board-after.html").as_uri())
        page.add_style_tag(content=".walk { display: none }")
        page.wait_for_timeout(300)
        shot = Path(out).with_suffix(".board.png")
        page.screenshot(path=str(shot), clip={"x": 0, "y": 0, "width": 1440, "height": 900})
        page.close()
        page = browser.new_page(viewport={"width": 1500, "height": 1000}, device_scale_factor=1)
        html = Path(out).with_suffix(".html")
        html.write_text(HTML.format(fonts=FONTS, shot=shot.as_uri()), encoding="utf-8")      # a file, so local fonts and pictures load
        page.goto(html.as_uri(), wait_until="load")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(400)
        page.screenshot(path=str(out), clip={"x": 0, "y": 0, "width": 1500, "height": 1000})
        browser.close()
    shot.unlink()
    html.unlink()
    return Path(out)


if __name__ == "__main__":
    print(make(Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "docs" / "pictures" / "cover.png")))
