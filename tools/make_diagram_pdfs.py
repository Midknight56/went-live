"""Make the two drawings as pictures and as PDF (the entry form takes PDF only): vector, one page each, on the theme's dark ground.
Both are drawn in SVG, 1500 x 1000, with their fonts inside: docs/diagrams/architecture.svg and flow.svg. Each gives docs/pictures/<name>.png
(3000 x 2000) and <name>.pdf. Usage: python tools/make_diagram_pdfs.py"""
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("architecture", "flow")


def picture_from_svg(svg: Path, png: Path, pdf: Path) -> None:
    """One drawing (1500 x 1000 shown at 2 times) and its one page PDF, from the SVG."""
    page_html = ("<!doctype html><style>@page { size: 1500px 1000px; margin: 0 } body { margin: 0 } svg { display: block }</style>"
                 + svg.read_text(encoding="utf-8"))
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--mute-audio"])
        page = browser.new_page(viewport={"width": 1500, "height": 1000}, device_scale_factor=2)
        page.set_content(page_html)
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(300)
        page.screenshot(path=str(png))
        page.pdf(path=str(pdf), width="1500px", height="1000px", print_background=True, page_ranges="1")
        browser.close()


def main():
    pictures = ROOT / "docs" / "pictures"
    for name in NAMES:
        picture_from_svg(ROOT / "docs" / "diagrams" / f"{name}.svg", pictures / f"{name}.png", pictures / f"{name}.pdf")
        print(pictures / f"{name}.pdf", "1500 x 1000")


if __name__ == "__main__":
    main()
