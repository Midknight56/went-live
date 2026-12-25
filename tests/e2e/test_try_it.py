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
    page.locator('a.tile[href="card.html"]').click()                     # the deal the walk follows (the other tiles open their own pages)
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


def test_a_tile_of_another_deal_opens_its_page_and_back_returns_to_the_board_it_came_from(walker):
    opener, _ = walker
    for board, prefix in (("index.html", "card-"), ("board-after.html", "card-after-")):
        for width, height in ((1366, 768), (390, 844)):
            page = opener(board, width, height)
            page.locator('a.tile[href^="%s"]' % prefix).first.click()
            assert page.url.rsplit("/", 1)[1].startswith(prefix)
            assert page.get_by_test_id("walk").is_visible()
            page.get_by_test_id("back-to-board").click()
            assert page.url.endswith(board), (board, page.url)


@pytest.mark.parametrize("size", [(1366, 768), (390, 844)])
@pytest.mark.parametrize("name", ["index.html", "card.html", "decide.html", "receipt.html", "board-after.html", "agent.html", "about.html",
                                  "card-O16579404.html", "card-after-O16579406.html"])
def test_no_cut_word_and_the_spacing_holds_at_desktop_and_phone_width(walker, name, size):
    opener, _ = walker
    page = opener(name, *size)
    measure(page, allow_empty=True)


def test_the_logo_goes_to_the_board_the_reader_is_on_before_and_after_the_approval(walker):
    opener, _ = walker
    for name, board in (("index.html", "index.html"), ("card.html", "index.html"), ("decide.html", "index.html"), ("receipt.html", "board-after.html"),
                        ("board-after.html", "board-after.html"), ("agent.html", "board-after.html"), ("card-after-O16579404.html", "board-after.html")):
        page = opener(name)
        page.locator("a.brand").click()
        assert page.url.endswith("/" + board), (name, page.url)


def test_about_goes_back_to_the_page_the_reader_came_from_and_to_step_six_when_there_is_none(walker):
    opener, _ = walker
    for start in ("card.html", "receipt.html", "card-O16579404.html"):
        page = opener(start)
        page.get_by_role("link", name="About").last.click()
        assert page.url.endswith("about.html")
        page.get_by_role("link", name="Back").first.click()
        assert page.url.endswith("/" + start), (start, page.url)
    page = opener("about.html")
    page.get_by_role("link", name="Back").first.click()
    assert page.url.endswith("agent.html")


def test_the_logo_on_about_follows_where_the_reader_came_from(walker):
    opener, _ = walker
    page = opener("card.html")
    page.get_by_role("link", name="About").last.click()
    page.locator("a.brand").click()
    assert page.url.endswith("/index.html")
    page = opener("receipt.html")
    page.get_by_role("link", name="About").last.click()
    page.locator("a.brand").click()
    assert page.url.endswith("/board-after.html")


def test_the_clock_in_the_walk_stands_still(walker):
    opener, _ = walker
    page = opener("index.html")
    first = page.get_by_test_id("chip-clock").inner_text()
    page.wait_for_timeout(2300)
    assert page.get_by_test_id("chip-clock").inner_text() == first


def test_a_phone_drops_the_dot_before_the_pill_and_a_desktop_keeps_it(walker):
    opener, _ = walker
    for width, height, shown in ((390, 844, "none"), (1366, 768, "inline")):
        page = opener("card.html", width, height)
        assert page.locator(".meta .sep").first.evaluate("e => getComputedStyle(e).display") == ("none" if shown == "none" else "inline"), width


def test_on_a_phone_the_receipt_shows_who_approved_in_the_first_view(walker):
    opener, _ = walker
    page = opener("receipt.html", 390, 844)
    box = page.get_by_test_id("approved-by").bounding_box()
    assert box and box["y"] + box["height"] <= 844, box


def test_show_all_looks_like_a_control_and_says_show_less_when_open(walker):
    opener, _ = walker
    page = opener("agent.html", 390, 844)
    summary = page.locator("details.show-all > summary").first
    box = summary.bounding_box()
    assert box["height"] >= 44, box
    assert summary.evaluate("e => getComputedStyle(e).textDecorationLine") == "underline"
    assert "Show all" in summary.inner_text() and "Show less" not in summary.inner_text()
    summary.click()
    assert "Show less" in summary.inner_text() and "Show all" not in summary.inner_text()
