"""The try-it folder in a browser: offline, fast, every step works, nothing cut at desktop and phone width."""
import sys
import time
from pathlib import Path

import pytest

from tests.e2e.conftest import measure

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    import build_try_it
    out = tmp_path_factory.mktemp("try") / "try-it"
    build_try_it.build(out)
    return out


@pytest.fixture
def walker(browser, folder):
    """Open try-it pages with every request that is not a local file refused and counted."""
    left, problems, contexts = [], [], []

    def opener(name="index.html", width=1366, height=768):
        context = browser.new_context(viewport={"width": width, "height": height})
        contexts.append(context)
        context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(("file:", "data:")) else (left.append(route.request.url), route.abort()))
        page = context.new_page()
        page.on("pageerror", lambda e: problems.append(str(e)))
        page.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
        page.goto((folder / name).as_uri())
        return page

    yield opener, left
    for c in contexts:
        c.close()
    assert left == [], f"requests left the folder: {left}"
    assert problems == [], problems


def test_the_first_page_opens_in_under_two_seconds_with_no_request_leaving(walker):
    opener, left = walker
    start = time.perf_counter()
    page = opener()
    page.get_by_test_id("walk").wait_for()
    assert time.perf_counter() - start < 2.0
    assert left == []


def test_every_step_works_from_the_first_page_to_the_last_and_the_decision_is_passed_with_a_name(walker):
    opener, _ = walker
    page = opener()
    seen = [page.url.rsplit("/", 1)[1]]
    for _ in range(6):
        if page.url.endswith("decide.html"):
            assert page.get_by_test_id("next").count() == 0, "the decision step has no Next"
            page.get_by_test_id("go-decision").click()
            page.get_by_label("Your name").fill("Maya Okoro")
            page.get_by_test_id("approve").click()
        else:
            page.get_by_test_id("next").click()
        page.get_by_test_id("walk").wait_for()
        seen.append(page.url.rsplit("/", 1)[1])
    assert seen == ["index.html", "card.html", "decide.html", "receipt.html", "board-after.html", "agent.html", "about.html"]
    page.get_by_test_id("next").click()
    assert page.url.endswith("index.html")


def test_the_decision_step_has_no_next_and_its_one_link_goes_to_the_box(walker):
    opener, _ = walker
    for width, height in ((1366, 768), (390, 844)):
        page = opener("decide.html", width, height)
        assert page.get_by_test_id("next").count() == 0
        page.get_by_test_id("go-decision").click()
        assert page.url.endswith("decide.html#decide-title")
        assert page.get_by_label("Your name").is_visible()


def test_the_name_box_starts_empty_with_the_placeholder_your_name(walker):
    opener, _ = walker
    page = opener("decide.html")
    box = page.get_by_label("Your name")
    assert box.input_value() == "" and box.get_attribute("placeholder") == "Your name"
    assert not page.get_by_test_id("name-needed").is_visible()


def test_the_deal_tile_the_ask_button_and_the_approve_button_each_go_on(walker):
    opener, _ = walker
    page = opener()
    page.locator("a.tile").first.click()
    assert page.url.endswith("card.html")
    page.get_by_test_id("propose").click()
    assert page.url.endswith("decide.html")
    page.get_by_label("Your name").fill("Dana Reyes")
    page.get_by_test_id("approve").click()
    assert page.url.endswith("receipt.html") and page.get_by_test_id("stamp").is_visible()


def test_step_six_shows_the_recorded_answer_as_text_that_can_be_read_on_a_phone(walker):
    opener, _ = walker
    page = opener("agent.html", 390, 844)
    assert page.get_by_text("Requirements not met").is_visible()
    size = page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('.agent-body p')).fontSize)")
    assert size >= 14, size
    assert page.evaluate("() => document.documentElement.scrollWidth") <= 390


def test_a_typed_name_is_what_the_receipt_shows(walker):
    opener, _ = walker
    page = opener("decide.html")
    page.get_by_label("Your name").fill("Maya Okoro")
    page.get_by_test_id("approve").click()
    page.wait_for_url("**/receipt.html")
    assert page.get_by_test_id("approved-by").inner_text().strip() == "Maya Okoro"


def test_an_empty_name_keeps_you_on_the_page_and_says_why(walker):
    opener, _ = walker
    page = opener("decide.html")
    page.get_by_label("Your name").fill("   ")
    page.get_by_test_id("approve").click()
    assert page.url.endswith("decide.html")
    assert page.get_by_test_id("name-needed").is_visible()
    assert "Type your name first" in page.get_by_test_id("name-needed").inner_text()


@pytest.mark.parametrize("size", [(1366, 768), (390, 844)])
@pytest.mark.parametrize("name", ["index.html", "card.html", "decide.html", "receipt.html", "board-after.html", "agent.html", "about.html"])
def test_no_cut_word_and_the_spacing_holds_at_desktop_and_phone_width(walker, name, size):
    opener, _ = walker
    page = opener(name, *size)
    measure(page, allow_empty=True)
