"""The honest note about the film lives outside the film: the About page and the README."""
import re
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from went_live import demo
from went_live.web.app import create_app

ROOT = Path(__file__).resolve().parents[2]
HOST = "http://127.0.0.1:8767"
HEADING = "What runs on real data in the film"
REFUSAL = "Specify a valid solution before moving the opportunity to \"Committed\" or \"Launched\" stage."


def text_of(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


@pytest.fixture(params=[True, False], ids=["showcase", "marked"])
def client(request, settings, now):
    svc = demo.build(settings, session_gap=0, showcase=request.param)
    return TestClient(create_app(svc, background=False), base_url=HOST)


def test_the_about_page_holds_the_note(client):
    text = text_of(client.get("/about").text)
    assert HEADING in text
    assert "wentlive-a" in text and "synthetic" in text and "5 of 5" in text
    assert REFUSAL.replace('"', "&quot;") in client.get("/about").text or REFUSAL in text


def test_the_readme_holds_the_note_the_film_address_and_the_try_it_address():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"## {HEADING}" in readme
    assert re.search(r"Film \(2:49\): https://www\.youtube\.com/watch\?v=[\w-]{11}\n", readme)      # the one place of the address: the README line
    assert "https://went-live-walk.pages.dev/" in readme
    assert "FILM_URL_HERE" not in readme and "TRY_IT_URL_HERE" not in readme and "Built from 21 to 25 December 2026" in readme
    assert "The demo video is not made yet" not in readme
    assert REFUSAL in readme and "0 solutions" in readme
    section = readme.split(f"## {HEADING}")[1].split("\n## ")[0]
    assert not re.search(r"\w\s[-\u2013\u2014]\s\w", section) and "support" not in section.lower()


def test_the_note_says_which_steps_are_real_and_which_are_not():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    section = readme.split(f"## {HEADING}")[1].split("\n## ")[0]
    for real in ("stack", "proof", "agent", "tier numbers"):
        assert real in section
    for synthetic in ("the one yes", "the write and the read back", "LAUNCHED stamp", "meter", "closing board"):
        assert synthetic in section
