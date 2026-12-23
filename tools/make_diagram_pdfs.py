"""Make the two diagrams as PDF (the entry form takes PDF only): vector, one page each, from the same sources as the PNG files,
on the theme's dark ground. Usage: python tools/make_diagram_pdfs.py   (needs Node; downloads the diagram tool once)"""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("architecture", "flow")


def main():
    npx = shutil.which("npx.cmd") or shutil.which("npx")
    work = Path(tempfile.mkdtemp())
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--mute-audio"])
        for name in NAMES:
            svg = work / f"{name}.svg"
            subprocess.run([npx, "--yes", "@mermaid-js/mermaid-cli@12.2.0", "-i", str(ROOT / "docs" / "diagrams" / f"{name}.mmd"), "-o", str(svg),
                            "-c", str(ROOT / "docs" / "diagrams" / "mermaid.config.json"), "-b", "#060b16"], check=True, cwd=ROOT)
            text = svg.read_text(encoding="utf-8")
            box = [float(x) for x in re.search(r'viewBox="([^"]+)"', text).group(1).split()]
            width, height = round(box[2]), round(box[3])
            html = work / f"{name}.html"
            html.write_text(f'<!doctype html><meta charset="utf-8"><style>@page {{ size: {width}px {height}px; margin: 0 }}'
                            f'html, body {{ margin: 0; background: #060b16 }} svg {{ display: block; width: {width}px; height: {height}px }}</style>{text}',
                            encoding="utf-8")
            page = browser.new_page()
            page.goto(html.as_uri())
            target = ROOT / "docs" / "pictures" / f"{name}.pdf"
            page.pdf(path=str(target), print_background=True, width=f"{width}px", height=f"{height}px", margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
            page.close()
            print(target, f"{width} x {height}")
        browser.close()


if __name__ == "__main__":
    main()
