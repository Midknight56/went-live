"""The try-it folder: built by tools/build_try_it.py from the running app. Checks on the files; the browser checks are in tests/e2e/test_try_it.py."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

# the only places a saved page may link to: AWS pages and our own public repository
OUTSIDE = ("https://aws.amazon.com/", "https://docs.aws.amazon.com/", "https://github.com/Midknight56/went-live")
LABELS = re.compile(r"\b(demo|sample|stand.?in|simulated|fake|sandbox|fictional|synthetic)\b", re.I)


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    import build_try_it
    out = tmp_path_factory.mktemp("try") / "try-it"
    build_try_it.build(out)
    return out


HASH = re.compile(r"\b[0-9a-f]{40,}\b")


def account_like(text):
    """A run of 12 digits that is not part of a record hash. A hash is random, and sometimes holds 12 digits in a row."""
    return re.search(r"(?<![\d.\u2022])\d{12}(?!\d)", HASH.sub("", text))


def text_of(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_the_folder_holds_the_seven_pages_and_its_own_files(folder):
    names = {p.name for p in folder.iterdir()}
    assert {"index.html", "card.html", "agent.html", "decide.html", "receipt.html", "board-after.html", "about.html", "static", "walk.js"} <= names


def test_every_link_and_picture_points_to_a_file_in_the_folder(folder):
    for page in folder.glob("*.html"):
        html = page.read_text(encoding="utf-8")
        for ref in re.findall(r'(?:href|src)="([^"]*)"', html):
            if ref.startswith("data:"):
                continue
            if ref.startswith("https://"):
                assert ref.startswith(OUTSIDE), f"{page.name}: {ref} is a link to a place that is not named"
                continue
            assert not re.match(r"[a-z]+:|//|/", ref), f"{page.name}: {ref} leaves the folder"
            assert (folder / ref.split("#")[0]).exists(), f"{page.name}: {ref} does not exist"
        for tag in re.findall(r'<a [^>]*href="https://[^"]*"[^>]*>', html):
            assert 'rel="noopener noreferrer"' in tag and 'target="_blank"' in tag, f"{page.name}: {tag}"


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


def test_only_step_six_carries_agent_words_and_they_are_the_recorded_real_ones(folder):
    for page in folder.glob("*.html"):
        html = page.read_text(encoding="utf-8")
        if page.name == "agent.html":
            continue
        assert "written by the aws agent" not in text_of(html).lower(), page.name
        assert 'class="ai"' not in html, page.name
    html = (folder / "agent.html").read_text(encoding="utf-8")
    text = text_of(html)
    assert "<img" not in html, "step 6 is text, not a picture"
    assert "Written by the AWS agent. Check it." in text
    for words in ("Requirements met", "Requirements not met", "Note on stage jump", "I will not change the opportunity until you approve."):
        assert words in text, words
    assert 'href="https://docs.aws.amazon.com/partner-central/latest/builder-guide/creating-a-solution.html"' in html
    assert "Live Card Orchard" in text and "Harbour" not in text


def test_step_six_says_in_its_own_banner_that_it_is_a_real_run_on_another_deal(folder):
    html = (folder / "agent.html").read_text(encoding="utf-8")
    banner = text_of(re.search(r'<nav class="walk".*?</nav>', html, re.S).group(0))
    assert "real answer from AWS's agent" in banner and "22 Dec 2026" in banner and "another deal" in banner
    assert "says what is still missing" in banner


def test_the_receipt_links_go_to_the_card_and_the_start(folder):
    html = (folder / "receipt.html").read_text(encoding="utf-8")
    assert re.search(r'<a href="card.html">The card</a>', html)
    assert '<a class="brand" href="index.html">' in html
    assert 'href="decide.html">The card' not in html


def test_the_about_page_links_the_repository_and_the_tier_source_is_a_link(folder):
    about = (folder / "about.html").read_text(encoding="utf-8")
    assert '<a href="https://github.com/Midknight56/went-live"' in about
    for name in ("index.html", "board-after.html"):
        html = (folder / name).read_text(encoding="utf-8")
        assert '<a href="https://aws.amazon.com/partners/services-tiers/"' in html, name


def test_the_name_box_takes_a_name_and_the_receipt_has_a_place_for_it(folder):
    decide = (folder / "decide.html").read_text(encoding="utf-8")
    assert "readonly" not in decide
    assert 'data-walk="approve"' in decide and 'src="walk.js"' in decide
    receipt = (folder / "receipt.html").read_text(encoding="utf-8")
    assert 'data-testid="approved-by"' in receipt and 'src="walk.js"' in receipt
    assert (folder / "walk.js").exists()


def test_the_walk_has_a_next_link_on_every_page_but_the_decision_and_ends_where_it_started(folder):
    order = ["index.html", "card.html", "decide.html", "receipt.html", "board-after.html", "agent.html", "about.html"]
    for i, name in enumerate(order):
        html = (folder / name).read_text(encoding="utf-8")
        if name == "decide.html":
            assert 'data-testid="next"' not in html
            assert 'href="#decide-title" data-testid="go-decision">Go to your decision</a>' in html
            continue
        nxt = re.search(r'<a class="btn primary" href="([^"]+)" data-testid="next">', html).group(1)
        assert nxt == (order[i + 1] if i + 1 < len(order) else "index.html")


def test_the_walk_banners_say_why_the_meter_counts_two_and_then_three(folder):
    first = text_of(re.search(r'<nav class="walk".*?</nav>', (folder / "index.html").read_text(encoding="utf-8"), re.S).group(0))
    assert "The meter counts 2 deals launched earlier." in first
    after = text_of(re.search(r'<nav class="walk".*?</nav>', (folder / "board-after.html").read_text(encoding="utf-8"), re.S).group(0))
    assert "3 launched now: the 2 earlier ones and this one." in after
    for name in ("index.html", "board-after.html"):
        assert "earlier" not in text_of(re.sub(r'<nav class="walk".*?</nav>', "", (folder / name).read_text(encoding="utf-8"), flags=re.S)), name


def test_the_card_opens_the_decision_and_the_decision_banner_names_the_next_act(folder):
    card = (folder / "card.html").read_text(encoding="utf-8")
    assert re.search(r'<a class="btn primary" href="decide.html" data-testid="propose">Ask the AWS agent</a>', card)
    decide = (folder / "decide.html").read_text(encoding="utf-8")
    banner = text_of(re.search(r'<nav class="walk".*?</nav>', decide, re.S).group(0))
    assert "The agent has read the proof and asks for your yes. Type your name and press Approve." in banner


def test_the_name_box_is_empty_and_the_message_for_an_empty_name_is_the_apps_own(folder):
    decide = (folder / "decide.html").read_text(encoding="utf-8")
    assert re.search(r'<input id="approver" name="approver" value="" placeholder="Your name"', decide)
    assert "Dana" not in decide
    assert re.search(r'data-testid="name-needed" hidden>\s*Type your name first', decide)


def test_the_about_page_has_one_button_that_starts_again(folder):
    html = (folder / "about.html").read_text(encoding="utf-8")
    assert html.count('data-testid="next"') == 1 and "Back to the start" not in html and html.count("Start again") == 1


def test_the_folder_holds_no_account_number_secret_or_local_path(folder):
    for path in folder.rglob("*"):
        if path.is_file() and path.suffix in (".html", ".css", ".js"):
            text = path.read_text(encoding="utf-8", errors="replace")
            assert not account_like(text), path.name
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


def test_a_record_hash_that_holds_twelve_digits_in_a_row_is_not_taken_for_an_account_number():
    twelve = "776483" + "476568"                              # written in two parts so the repository holds no 12 digit number
    assert not account_like("Raw record SHA-256: ab" + twelve + "cdef" * 10)
    assert account_like("Account " + twelve + " is shown")


def test_the_walk_does_not_show_the_refusal_warning_because_its_deal_has_nothing_open(folder):
    for name in ("card.html", "decide.html"):
        assert "AWS can refuse Launched" not in text_of((folder / name).read_text(encoding="utf-8")), name
