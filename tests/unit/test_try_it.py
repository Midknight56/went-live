"""The try-it folder: built by tools/build_try_it.py from the running app. Checks on the files; the browser checks are in tests/e2e/test_try_it.py."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

LABELS = re.compile(r"\b(demo|sample|stand.?in|simulated|fake|sandbox|fictional|synthetic)\b", re.I)


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    import build_try_it
    out = tmp_path_factory.mktemp("try") / "try-it"
    build_try_it.build(out)
    return out


def text_of(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_the_folder_holds_the_seven_pages_and_its_own_files(folder):
    names = {p.name for p in folder.iterdir()}
    assert {"index.html", "card.html", "agent.html", "decide.html", "receipt.html", "board-after.html", "about.html", "static", "pictures"} <= names


def test_every_link_and_picture_points_to_a_file_in_the_folder(folder):
    for page in folder.glob("*.html"):
        html = page.read_text(encoding="utf-8")
        for ref in re.findall(r'(?:href|src)="([^"]*)"', html):
            if ref.startswith("data:"):
                continue
            assert not re.match(r"[a-z]+:|//|/", ref), f"{page.name}: {ref} leaves the folder"
            assert (folder / ref).exists(), f"{page.name}: {ref} does not exist"


def test_no_form_and_no_dead_control_is_left(folder):
    for page in folder.glob("*.html"):
        html = page.read_text(encoding="utf-8")
        assert "<form" not in html and "<button" not in html, page.name
        assert 'href="#"' not in html and "javascript:" not in html
        assert not re.search(r'<div class="tile"[^>]*href=', html)


def test_no_label_word_on_any_page_but_the_about_part_may_say_invented(folder):
    for page in folder.glob("*.html"):
        text = text_of(page.read_text(encoding="utf-8"))
        assert not LABELS.search(text), f"{page.name}: {LABELS.search(text).group(0)}"
    assert "invented" in text_of((folder / "about.html").read_text(encoding="utf-8"))
    assert "invented" not in " ".join(text_of(p.read_text(encoding="utf-8")) for p in folder.glob("*.html") if p.name != "about.html").lower()


def test_no_block_written_as_the_agents_is_on_a_saved_page(folder):
    """Only the recorded picture of the real answer carries the agent's words."""
    for page in folder.glob("*.html"):
        text = text_of(page.read_text(encoding="utf-8")).lower()
        assert "written by the aws agent" not in text, page.name
        assert 'class="ai"' not in page.read_text(encoding="utf-8")
    agent = (folder / "agent.html").read_text(encoding="utf-8")
    assert "pictures/real-agent-card.png" in agent and "exactly as recorded" in agent


def test_the_walk_has_a_next_link_on_every_page_and_ends_where_it_started(folder):
    order = ["index.html", "card.html", "agent.html", "decide.html", "receipt.html", "board-after.html", "about.html"]
    for i, name in enumerate(order):
        html = (folder / name).read_text(encoding="utf-8")
        nxt = re.search(r'<a class="btn primary" href="([^"]+)" data-testid="next">', html).group(1)
        assert nxt == (order[i + 1] if i + 1 < len(order) else "index.html")


def test_the_folder_holds_no_account_number_secret_or_local_path(folder):
    for path in folder.rglob("*"):
        if path.is_file() and path.suffix in (".html", ".css", ".js"):
            text = path.read_text(encoding="utf-8", errors="replace")
            assert not re.search(r"(?<![\d.•])\d{12}(?!\d)", text), path.name
            assert not re.search(r"[A-Za-z]:\\+Users|AKIA|ASIA|secret", text, re.I), path.name
            assert "C:/" not in text and "/home/" not in text


def test_the_folder_is_small_enough_to_open_at_once(folder):
    size = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
    assert size < 3_000_000


def test_the_style_file_names_its_fonts_by_a_path_inside_the_folder(folder):
    css = (folder / "static" / "app.css").read_text(encoding="utf-8")
    assert 'url("/' not in css and "http" not in re.sub(r"/\*.*?\*/", "", css, flags=re.S).replace("http-equiv", "")
    for font in re.findall(r'url\("([^"]+)"\)', css):
        assert (folder / "static" / font).exists(), font
