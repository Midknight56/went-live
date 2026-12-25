"""The launch board look: one theme, local fonts, the arc meter, three lanes, true chips, the showcase switch."""
import re
import struct
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pckit.fake import client_error
from went_live import demo
from went_live.web.app import create_app

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "src" / "went_live" / "web"
CSS = (WEB / "static" / "app.css").read_text(encoding="utf-8")
HOST = "http://127.0.0.1:8767"

# An independent copy of the arc scale: the tier numbers sit at these places on the arc (0 is the left end, 1 the right end).
ANCHORS = [(0, 0.0), (3, 0.15), (20, 0.5), (50, 1.0)]


def expected_fraction(count):
    count = max(0, min(count, ANCHORS[-1][0]))
    for (a, pa), (b, pb) in zip(ANCHORS, ANCHORS[1:]):
        if count <= b:
            return pa + (pb - pa) * (count - a) / (b - a)
    return 1.0


@pytest.fixture
def world(settings, now):
    svc = demo.build(settings, session_gap=0)
    return svc, TestClient(create_app(svc, background=False), base_url=HOST)


def text_of(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


# ---- one theme, local fonts -------------------------------------------------

def test_every_colour_is_a_named_value_at_the_top_of_the_css():
    root_block = re.search(r":root\s*\{(.*?)\}", CSS, re.S).group(1)
    assert "--green" in root_block and "--amber" in root_block and "--font-head" in root_block and "--radius" in root_block
    outside = CSS.replace(root_block, "")
    stray = re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|hsla?\([^)]*\)", outside)
    assert stray == [], f"colours written outside :root: {stray[:5]}"


def test_no_colour_is_written_in_a_template():
    bad = []
    for path in (WEB / "templates").glob("*.html"):
        text = path.read_text(encoding="utf-8")
        bad += [f"{path.name}: {m}" for m in re.findall(r"#[0-9a-fA-F]{6}\b|rgba?\(|style=\"[^\"]*color", text)]
    assert bad == []


def test_fonts_are_files_in_the_repo_and_nothing_calls_an_outside_host():
    faces = re.findall(r"url\(['\"]?([^)'\"]+)", CSS)
    assert len(faces) >= 5
    for url in faces:
        assert url.startswith("/static/fonts/"), url
        assert (WEB / "static" / url.removeprefix("/static/")).is_file(), url
    for path in [WEB / "static" / "app.css", WEB / "static" / "app.js", *(WEB / "templates").glob("*.html")]:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"(src|href)=\"https?://|@import|url\(['\"]?https?:|fonts\.googleapis|fonts\.gstatic", text), path.name


def test_the_font_licences_are_the_open_font_licence():
    for name in ("barlow-condensed", "barlow", "ibm-plex-mono"):
        text = (WEB / "static" / "fonts" / f"LICENSE-{name}.txt").read_text(encoding="utf-8")
        assert "SIL OPEN FONT LICENSE Version 1.1" in text


def test_theme_text_pairs_keep_a_contrast_of_4_5_to_1():
    def var(name):
        return re.search(rf"--{name}:\s*(#[0-9a-fA-F]{{6}})", CSS).group(1)

    def lum(hexcolour):
        rgb = [int(hexcolour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    def ratio(a, b):
        hi, lo = sorted((lum(var(a)), lum(var(b))), reverse=True)
        return (hi + 0.05) / (lo + 0.05)

    pairs = [("text", "ground"), ("text", "panel"), ("muted", "ground"), ("muted", "panel"), ("green", "ground"),
             ("green", "panel"), ("amber", "ground"), ("amber", "panel"), ("on-green", "green"), ("on-amber", "amber"),
             ("green", "launched-panel"), ("text", "launched-panel"), ("muted", "launched-panel")]
    low = {f"{a} on {b}": round(ratio(a, b), 2) for a, b in pairs if ratio(a, b) < 4.5}
    assert low == {}


# ---- the arc ----------------------------------------------------------------

def test_arc_position_follows_the_count():
    from went_live import arc
    for count in (0, 1, 2, 3, 7, 11.5, 19, 20, 35, 50, 80):
        assert arc.position(count) == pytest.approx(expected_fraction(count)), count
    steps = [arc.position(n) for n in range(0, 60)]
    assert steps == sorted(steps)


def test_arc_ticks_are_the_tier_numbers_from_the_tiers_file():
    from went_live import arc, tiers
    data = tiers.load_tiers()
    ticks = arc.ticks(data["tiers"])
    assert [t["number"] for t in ticks] == [3, 20, 50] == [t["launched"] for t in data["tiers"]]
    assert [t["name"] for t in ticks] == ["Select", "Advanced", "Premier"]
    assert [round(t["fraction"], 2) for t in ticks] == [0.15, 0.5, 1.0]


def test_board_arc_fill_matches_the_launched_count(world):
    svc, client = world
    html = client.get("/").text
    count = int(re.search(r'data-testid="meter-launched">(\d+)<', html).group(1))
    fill = re.search(r'data-testid="meter-fill"[^>]*data-fraction="([\d.]+)"', html) or \
        re.search(r'data-fraction="([\d.]+)"[^>]*data-testid="meter-fill"', html)
    assert fill, "the arc fill must carry its fraction"
    assert float(fill.group(1)) == pytest.approx(expected_fraction(count), abs=0.001)
    assert count == 2
    for number, name in ((3, "Select"), (20, "Advanced"), (50, "Premier")):
        assert re.search(rf'data-testid="arc-tick"[^>]*data-number="{number}"', html), number
        assert name.upper() in html.upper()


def test_board_keeps_every_meter_line(world):
    svc, client = world
    text = text_of(client.get("/").text)
    for line in ("2 launched in the last 365 days", "Next tier Select: 1 more launched. The monthly amount is reached.",
                 "Counted from your records. AWS decides tiers.", "https://aws.amazon.com/partners/services-tiers/", "2026-12-19",
                 "ISV Accelerate: 2 of 5 launched"):
        assert line in text, line


# ---- three lanes ------------------------------------------------------------

def test_board_has_three_lanes_with_counts_and_lamps(world):
    svc, client = world
    html = client.get("/").text
    lanes = re.findall(r'<section class="lane"[^>]*data-lane="(\w+)"[^>]*>(.*?)</section>', html, re.S)
    assert [name for name, _ in lanes] == ["not_live", "proof_ready", "launched"]
    counts = {name: int(re.search(r'data-testid="lane-count"[^>]*>\[?(\d+)\]?<', body).group(1)) for name, body in lanes}
    assert counts == {"not_live": 1, "proof_ready": 3, "launched": 0}
    lamps = {name: re.search(r'class="lamp (\w+)"', body).group(1) for name, body in lanes}
    assert lamps == {"not_live": "amber", "proof_ready": "amber", "launched": "green"}
    assert html.count('data-testid="tile"') == 4


def test_a_tile_carries_its_state_and_a_lamp(world):
    svc, client = world
    html = client.get("/").text
    assert 'data-state="evidence_ready"' in html and 'data-state="not_live"' in html
    assert len(re.findall(r'class="lamp (amber|green)"', html)) >= 3


# ---- chips that tell the truth ----------------------------------------------

def test_the_flow_drawing_names_the_button_ask_again():
    svg = (ROOT / "docs" / "diagrams" / "flow.svg").read_text(encoding="utf-8")
    assert "Ask again" in svg and "it makes a new request" in svg and ">Edit<" not in svg
    assert not (ROOT / "docs" / "diagrams" / "flow.mmd").exists(), "the flow is drawn in flow.svg"


def test_top_bar_chips_are_real_values(world):
    svc, client = world
    html = client.get("/").text
    assert re.search(r'data-testid="chip-clock"[^>]*>\s*UTC \d\d:\d\d:\d\d', html)
    assert re.search(r'data-testid="chip-catalog"[^>]*>[^<]*' + svc.settings.catalog, html)
    assert "connected" not in html.lower() and "system nominal" not in html.lower()
    assert 'data-testid="chip-read"' in html and "Deals loaded" in text_of(html) and "Records read" not in text_of(html)


def test_the_read_chip_says_so_when_the_read_fails(world):
    svc, client = world

    def broken(**kw):
        raise client_error("AccessDeniedException", "No access.", "ListOpportunities")
    svc.selling_client.list_opportunities = broken
    html = client.get("/").text
    chip = re.search(r'data-testid="chip-read".*?</span>', html, re.S).group(0)
    assert "Deals not loaded" in chip and "Deals loaded" not in chip and "Read failed" not in chip and "green" not in chip


def test_other_pages_show_the_clock_and_catalog_but_not_the_read_chip(world):
    svc, client = world
    html = client.get("/about").text
    assert 'data-testid="chip-clock"' in html and 'data-testid="chip-catalog"' in html
    assert 'data-testid="chip-read"' not in html


# ---- the showcase switch ----------------------------------------------------

@pytest.fixture
def showcase(settings, now):
    svc = demo.build(settings, session_gap=0, showcase=True)
    return svc, TestClient(create_app(svc, background=False), base_url=HOST)


def test_showcase_shows_no_fictional_and_no_demo_word(showcase):
    svc, client = showcase
    pages = ["/", "/about"] + [f"/launch/{r['id']}" for r in svc.db.list()]
    for path in pages:
        text = text_of(client.get(path).text).lower()
        assert "(fictional)" not in text and "demo" not in text, path
    html = client.get("/").text
    assert "Harbour Loom Foods" in html and "wentlive-a" in html and "wentlive-b" in html


def test_showcase_off_keeps_the_marked_names(world):
    svc, client = world
    html = client.get("/").text
    assert "Harbour Loom Foods (fictional)" in html and "wentlive-demo-a" in html


def test_showcase_about_page_says_the_names_are_invented(showcase):
    svc, client = showcase
    text = text_of(client.get("/about").text)
    assert "invented" in text and 'data-testid="about-demo"' in client.get("/about").text


def test_showcase_keeps_the_same_customers_and_states(tmp_path, now):
    from pckit import config
    def make(name, **kw):
        return demo.build(config.Settings(key_file=None, profile=None, data_dir=tmp_path / name, source_product="Went Live"), session_gap=0, **kw)
    svc_a, svc_b = make("a"), make("b", showcase=True)
    def names(svc):
        return sorted(s["Customer"]["Account"]["CompanyName"].replace(" (fictional)", "")
                      for s in svc.selling_client.list_opportunities(Catalog="Sandbox")["OpportunitySummaries"])
    assert names(svc_a) == names(svc_b)
    assert sorted(r["state"] for r in svc_a.db.list()) == sorted(r["state"] for r in svc_b.db.list())


# ---- the two diagrams -------------------------------------------------------

def test_architecture_diagram_box_has_no_sandbox_catalog_words():
    assert "Sandbox catalog" not in (ROOT / "docs" / "diagrams" / "architecture.svg").read_text(encoding="utf-8")
    assert "Sandbox catalog" not in (ROOT / "docs" / "diagrams" / "flow.svg").read_text(encoding="utf-8")
    assert not (ROOT / "docs" / "diagrams" / "architecture.mmd").exists(), "the architecture is drawn in architecture.svg"


def test_architecture_picture_is_the_svg_drawn_at_1500_by_1000_twice_and_gallery_11_is_the_same_picture():
    svg = (ROOT / "docs" / "diagrams" / "architecture.svg").read_text(encoding="utf-8")
    assert 'viewBox="0 0 1500 1000"' in svg and "http" not in svg.replace("http://www.w3.org/2000/svg", "")
    for text in ("Deploy role", "Client kit (pckit)", "A named person", "decision with a name", "Local database"):
        assert text in svg, text
    assert png_size(ROOT / "docs" / "pictures" / "architecture.png") == (3000, 2000)
    assert png_size(ROOT / "docs" / "pictures" / "gallery" / "11-architecture.png") == (1500, 1000)


def png_size(path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


def test_flow_picture_is_tall_enough_for_a_gallery():
    width, height = png_size(ROOT / "docs" / "pictures" / "flow.png")
    assert (width, height) == (3000, 2000), f"{width} x {height}: the flow is drawn at 1500 x 1000, shown at 2 times"
    width, height = png_size(ROOT / "docs" / "pictures" / "architecture.png")
    assert width / height <= 3.8


def test_showcase_hides_the_catalog_chip_and_every_sandbox_word_except_on_about(showcase, tmp_path, now):
    from pckit import config
    svc, client = showcase
    for path in ["/"] + [f"/launch/{r['id']}" for r in svc.db.list()]:
        text = text_of(client.get(path).text).lower()
        assert "sandbox" not in text, path
        assert 'data-testid="chip-catalog"' not in client.get(path).text
    assert "Sandbox" in text_of(client.get("/about").text)      # the About page keeps the fact
    plain = demo.build(config.Settings(key_file=None, profile=None, data_dir=tmp_path / "plain", source_product="Went Live"), session_gap=0)
    assert 'data-testid="chip-catalog"' in TestClient(create_app(plain, background=False), base_url=HOST).get("/").text   # no switch: the chip stays


def test_arc_geometry_spans_the_whole_width_and_stays_flat():
    from went_live import arc
    left, right = arc.point(0.0), arc.point(1.0)
    assert left["x"] == pytest.approx(11.0, abs=0.6) and right["x"] == pytest.approx(arc.WIDTH - 11.0, abs=0.6)
    assert left["y"] == pytest.approx(right["y"], abs=0.01)
    assert 0.05 < (left["y"] - arc.TOP) / arc.WIDTH < 0.12


@pytest.mark.parametrize("count", [0, 1, 2, 3, 10, 19, 20, 49, 50, 55])
def test_arc_drawing_for_counts_in_between_and_above(count):
    from went_live import arc, tiers
    drawn = arc.drawing(count, tiers.load_tiers()["tiers"])
    assert drawn["fraction"] == pytest.approx(expected_fraction(count), abs=0.0002)
    assert 0.0 <= drawn["fraction"] <= 1.0
    # a number above a tick is hidden when the big count would sit on top of it
    for tick in drawn["ticks"]:
        assert tick["show_number"] == (abs(tick["fraction"] - drawn["fraction"]) > 0.08)


def test_showcase_also_hides_the_mark_on_records_that_carry_it(showcase):
    """A real Sandbox record keeps its own name. With the switch on, the pages show it without the mark."""
    from went_live import intake
    svc, client = showcase
    oid = demo.add_deal(svc, "Zeta Textiles (fictional)", contact=("Priya", "Nair"))
    lid = intake.notify(svc.db, oid, "314159265358", "wentlive-e", "us-east-2", "run-77")
    for path in ("/", f"/launch/{lid}"):
        html = client.get(path).text
        assert "Zeta Textiles" in html and "(fictional)" not in html, path
    assert "Content-Length" not in client.get("/").headers or int(client.get("/").headers["content-length"]) == len(client.get("/").content)


def test_diagram_colours_are_theme_colours():
    """The two drawings in the repo use the app's own colours: every colour in them is a theme value."""
    root_block = re.search(r":root\s*\{(.*?)\}", CSS, re.S).group(1).lower()
    theme = set(re.findall(r"#[0-9a-f]{6}", root_block))
    for name in ("architecture", "flow"):
        text = (ROOT / "docs" / "diagrams" / f"{name}.svg").read_text(encoding="utf-8").lower()
        used = set(re.findall(r"#[0-9a-f]{6}", text))
        assert used and used <= theme, f"{name}: not in the theme: {sorted(used - theme)}"
