"""Browser checks of the launch board look: contrast, local fonts, the arc, the lanes, the stamp."""
import pytest

from tests.e2e.conftest import VIEWPORTS, measure
from tests.unit.test_look import expected_fraction

pytestmark = pytest.mark.e2e

CONTRAST = """
() => {
  const parse = c => { const m = c.match(/rgba?\\(([^)]+)\\)/); const p = m[1].split(/[ ,\\/]+/).filter(Boolean).map(Number); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
  const over = (top, under) => ({ r: top.r * top.a + under.r * (1 - top.a), g: top.g * top.a + under.g * (1 - top.a), b: top.b * top.a + under.b * (1 - top.a), a: 1 });
  const lin = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  const lum = c => 0.2126 * lin(c.r) + 0.7152 * lin(c.g) + 0.0722 * lin(c.b);
  const ground = e => {
    const chain = [];
    for (let n = e; n; n = n.parentElement) chain.push(n);
    let bg = { r: 255, g: 255, b: 255, a: 1 };
    for (const n of chain.reverse()) { const c = parse(getComputedStyle(n).backgroundColor); if (c.a > 0) bg = over(c, bg); }
    return bg;
  };
  const opacity = e => { let o = 1; for (let n = e; n; n = n.parentElement) o *= parseFloat(getComputedStyle(n).opacity); return o; };
  const fails = [], seen = {};
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let node, count = 0, worst = 99;
  while ((node = walker.nextNode())) {
    const host = node.parentElement;
    if (!node.data.trim() || !host || host.offsetParent === null || host.closest('[hidden], script, style, [disabled]')) continue;
    const bg = ground(host);
    const fg = over(Object.assign(parse(getComputedStyle(host).color), {}), bg);
    const o = opacity(host);
    const eff = over({ r: fg.r, g: fg.g, b: fg.b, a: o }, bg);
    const hi = Math.max(lum(eff), lum(bg)), lo = Math.min(lum(eff), lum(bg));
    const ratio = (hi + 0.05) / (lo + 0.05);
    count++; worst = Math.min(worst, ratio);
    if (ratio < 4.5) fails.push(ratio.toFixed(2) + ' for "' + node.data.trim().slice(0, 30) + '" in ' + host.tagName + '.' + host.className);
  }
  return { count, worst, fails };
}
"""

STAMPS = """
() => {
  const fails = [];
  const overlap = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
  for (const stamp of document.querySelectorAll('.stamp, .mini-stamp')) {
    if (stamp.offsetParent === null) continue;
    const box = stamp.getBoundingClientRect();
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      if (!node.data.trim() || stamp.contains(node) || !node.parentElement || node.parentElement.offsetParent === null) continue;
      if (node.parentElement.closest('[hidden]')) continue;
      const r = document.createRange(); r.selectNodeContents(node);
      for (const rect of r.getClientRects()) if (overlap(box, rect)) fails.push('stamp covers "' + node.data.trim().slice(0, 30) + '"');
    }
  }
  return fails;
}
"""

ARC = """
() => {
  const path = document.querySelector('[data-testid="meter-fill"]');
  const track = document.querySelector('[data-testid="arc-track"]');
  const svg = path.ownerSVGElement;
  const total = track.getTotalLength();
  const point = f => { const p = track.getPointAtLength(f * total); const m = track.getScreenCTM(); return { x: p.x * m.a + p.y * m.c + m.e, y: p.x * m.b + p.y * m.d + m.f }; };
  const dash = getComputedStyle(path).strokeDasharray.split(/[ ,]+/).map(parseFloat);
  const length = parseFloat(path.getAttribute('pathLength'));
  const fraction = dash[0] / length;
  const centre = el => { const r = el.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; };
  const tip = document.querySelector('[data-testid="arc-count"]');
  const tipAt = centre(tip), tipPoint = point(fraction);
  const ticks = [...document.querySelectorAll('[data-testid="arc-tick"]')].map(t => {
    const mark = t.querySelector('.arc-mark');
    const want = point(parseFloat(t.dataset.fraction));
    return { number: +t.dataset.number, dx: Math.abs(centre(mark).x - want.x), fraction: parseFloat(t.dataset.fraction) };
  });
  return { fraction, tipDx: Math.abs(tipAt.x - tipPoint.x), tip: tip.textContent.trim(), ticks, width: svg.getBoundingClientRect().width };
}
"""


def launched(page):
    return int(page.locator('[data-testid="meter-launched"]').inner_text())


@pytest.mark.parametrize("viewport", list(VIEWPORTS))
def test_text_keeps_a_contrast_of_4_5_to_1_on_every_page(site, open_page, viewport):
    harbour, pine = site.launch("Harbour"), site.launch("Pinecrest")
    open_page.allow_404()
    page = open_page("/", viewport)
    worst = []
    for path in ("/", f"/launch/{harbour['id']}", f"/launch/{pine['id']}", "/about", "/launch/wl-nope"):
        page.goto(site.base + path)
        result = page.evaluate(CONTRAST)
        assert result["count"] > 5 and result["fails"] == [], (path, result["fails"][:5])
        worst.append(result["worst"])
    page.goto(site.base + f"/launch/{harbour['id']}")
    page.get_by_test_id("propose").click()
    page.get_by_test_id("decide-form").wait_for()
    result = page.evaluate(CONTRAST)
    assert result["fails"] == [], result["fails"][:5]
    page.fill("#approver", "Dana Reyes")
    page.get_by_test_id("approve").click()
    page.get_by_test_id("stamp").wait_for()
    result = page.evaluate(CONTRAST)
    assert result["fails"] == [], result["fails"][:5]
    print("worst contrast", round(min(worst + [result["worst"]]), 2))


def test_the_contrast_check_catches_pale_text(site, open_page):
    page = open_page("/")
    assert page.evaluate(CONTRAST)["fails"] == []
    page.add_style_tag(content=".tile { color: #3a4a66 !important; }")
    assert page.evaluate(CONTRAST)["fails"] != []


@pytest.mark.parametrize("viewport", list(VIEWPORTS))
def test_the_page_loads_nothing_from_outside_and_the_fonts_come_from_the_repo(site, browser, viewport):
    width, height = VIEWPORTS[viewport]
    context = browser.new_context(viewport={"width": width, "height": height})
    page = context.new_page()
    urls = []
    page.on("request", lambda r: urls.append(r.url))
    page.goto(site.base + "/")
    page.evaluate("document.fonts.ready")
    outside = [u for u in urls if not u.startswith(site.base) and not u.startswith("data:")]
    assert outside == []
    fonts = [u for u in urls if "/static/fonts/" in u]
    assert any("barlow-condensed" in u for u in fonts) and any("ibm-plex-mono" in u for u in fonts)
    assert page.evaluate("document.fonts.check('700 20px \"Barlow Condensed\"') && document.fonts.check('500 14px \"IBM Plex Mono\"')")
    assert "Barlow Condensed" in page.evaluate("getComputedStyle(document.querySelector('h1')).fontFamily")
    context.close()


@pytest.mark.parametrize("viewport", list(VIEWPORTS))
def test_arc_fill_and_ticks_sit_where_the_count_says(site, open_page, viewport):
    page = open_page("/", viewport)
    count = launched(page)
    result = page.evaluate(ARC)
    assert result["fraction"] == pytest.approx(expected_fraction(count), abs=0.002)
    assert result["tipDx"] < 3, result
    assert [t["number"] for t in result["ticks"]] == [3, 20, 50]
    for tick in result["ticks"]:
        assert tick["fraction"] == pytest.approx(expected_fraction(tick["number"]), abs=0.002)
        assert tick["dx"] < 4, tick
    assert result["tip"] == str(count)
    measure(page)


def test_arc_moves_with_the_count(site, open_page):
    """Launching one more deal moves the filled part to the new count."""
    harbour = site.launch("Harbour")
    page = open_page("/")
    before = page.evaluate(ARC)["fraction"]
    page.goto(site.base + f"/launch/{harbour['id']}")
    page.get_by_test_id("propose").click()
    page.get_by_test_id("decide-form").wait_for()
    page.fill("#approver", "Dana Reyes")
    page.get_by_test_id("approve").click()
    page.get_by_test_id("stamp").wait_for()
    page.goto(site.base + "/")
    after = page.evaluate(ARC)
    assert launched(page) == 3
    assert after["fraction"] > before and after["fraction"] == pytest.approx(0.15, abs=0.002)
    assert after["tipDx"] < 3


def test_the_arc_check_catches_a_wrong_fill(site, open_page):
    page = open_page("/")
    page.add_style_tag(content="[data-testid='meter-fill'] { stroke-dasharray: 700 1000 !important; }")
    assert page.evaluate(ARC)["tipDx"] > 3


@pytest.mark.parametrize("viewport", list(VIEWPORTS))
def test_three_lanes_with_the_right_lamps(site, open_page, viewport):
    page = open_page("/", viewport)
    lanes = page.locator("section.lane")
    assert lanes.count() == 3
    colours = page.evaluate("""() => { const css = getComputedStyle(document.documentElement);
      return { amber: css.getPropertyValue('--amber').trim().toLowerCase(), green: css.getPropertyValue('--green').trim().toLowerCase(),
               lamps: [...document.querySelectorAll('section.lane > header .lamp')].map(l => getComputedStyle(l).backgroundColor) }; }""")
    hexrgb = lambda h: "rgb(%d, %d, %d)" % tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    assert colours["lamps"] == [hexrgb(colours["amber"]), hexrgb(colours["amber"]), hexrgb(colours["green"])]
    boxes = [lanes.nth(i).bounding_box() for i in range(3)]
    if viewport == "phone":
        assert boxes[0]["y"] < boxes[1]["y"] < boxes[2]["y"] and max(b["width"] for b in boxes) <= 390
    else:
        assert boxes[0]["x"] < boxes[1]["x"] < boxes[2]["x"] and len({round(b["y"]) for b in boxes}) == 1
    measure(page)


@pytest.mark.parametrize("viewport", list(VIEWPORTS))
def test_the_stamp_never_covers_text(site, open_page, viewport):
    harbour = site.launch("Harbour")
    page = open_page("/", viewport)
    assert page.evaluate(STAMPS) == []
    page.goto(site.base + f"/launch/{harbour['id']}")
    page.get_by_test_id("propose").click()
    page.get_by_test_id("decide-form").wait_for()
    page.fill("#approver", "Dana Reyes")
    page.get_by_test_id("approve").click()
    page.get_by_test_id("stamp").wait_for()
    assert page.evaluate(STAMPS) == []
    page.get_by_text("The card").click()
    assert page.evaluate(STAMPS) == []
    page.goto(site.base + "/")
    assert page.locator(".tile .mini-stamp").count() == 1
    assert page.evaluate(STAMPS) == []


def launch_harbour(site):
    """Take the Harbour deal all the way to Launched, so the board has a Launched card."""
    from went_live import agent_steps, apply as apply_mod
    row = site.launch("Harbour")
    agent_steps.propose(site.services, row["id"])
    apply_mod.apply(site.services, row["id"], "approve", "Dana Reyes", None)
    return row


def test_the_stamp_check_catches_a_cover(site, open_page):
    launch_harbour(site)
    page = open_page("/")
    assert page.evaluate(STAMPS) == []
    page.add_style_tag(content=".mini-stamp { position: absolute !important; left: 8px; top: 8px; }")
    assert page.evaluate(STAMPS) != []


def test_the_launched_card_has_a_green_edge_and_glow_and_the_others_do_not(site, open_page):
    launch_harbour(site)
    page = open_page("/")
    cards = page.evaluate("""() => [...document.querySelectorAll('.tile')].map(t => ({ state: t.dataset.state, edge: getComputedStyle(t).borderTopColor, glow: getComputedStyle(t).boxShadow }))""")
    green = page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--green').trim()")
    rgb = "rgb(%d, %d, %d)" % tuple(int(green[i:i + 2], 16) for i in (1, 3, 5))
    launched_cards = [c for c in cards if c["state"] == "launched"]
    assert len(launched_cards) == 1 and launched_cards[0]["edge"] == rgb and "rgba" in launched_cards[0]["glow"]
    others = [c for c in cards if c["state"] != "launched"]
    assert others and all(c["edge"] != rgb for c in others)


SPAN = """
() => {
  const path = document.querySelector('[data-testid="arc-track"]');
  const track = path.getBoundingClientRect();           // the line itself, without its thickness
  const scale = path.ownerSVGElement.getBoundingClientRect().width / path.ownerSVGElement.viewBox.baseVal.width;
  const half = parseFloat(getComputedStyle(path).strokeWidth) / 2 * scale;   // half the thickness, as drawn
  const lanes = document.querySelector('.lanes, .panel.empty, .meter-panel').getBoundingClientRect();
  return { arcLeft: track.left - half, arcRight: track.right + half, rowLeft: lanes.left, rowRight: lanes.right };
}
"""


@pytest.mark.parametrize("viewport", list(VIEWPORTS))
def test_the_arc_is_as_wide_as_the_row_of_lanes(site, open_page, viewport):
    page = open_page("/", viewport)
    span = page.evaluate(SPAN)
    assert abs(span["arcLeft"] - span["rowLeft"]) <= 3 and abs(span["arcRight"] - span["rowRight"]) <= 3, span


def serve_with(tmp_path, launched_extra):
    """A site whose Partner Central holds `launched_extra` more Launched deals than the demo."""
    import socket, threading, time
    import uvicorn
    from pckit import clock, config
    from went_live import demo
    from went_live.web.app import create_app
    settings = config.Settings(key_file=None, profile=None, data_dir=tmp_path / "data", source_product="Went Live")
    services = demo.build(settings, session_gap=0)
    today = clock.utcnow().date().isoformat()
    for i in range(launched_extra):
        demo.add_deal(services, f"Extra Customer {i:03d} (fictional)", stage="Launched", spend="100.00", closed=today)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(services, port=port), host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.1)
    return server, thread, f"http://127.0.0.1:{port}"


@pytest.mark.parametrize("extra,expected", [(8, 10), (18, 20), (53, 55)])
def test_arc_for_ten_twenty_and_more_than_fifty(browser, tmp_path, extra, expected):
    """Between two ticks, on a tick, and past the last tick: the fill and the big count sit where the count belongs."""
    server, thread, base = serve_with(tmp_path, extra)
    try:
        for width, height in ((1440, 900), (390, 844)):
            context = browser.new_context(viewport={"width": width, "height": height})
            page = context.new_page()
            page.goto(base + "/")
            assert launched(page) == expected
            result = page.evaluate(ARC)
            assert result["fraction"] == pytest.approx(expected_fraction(expected), abs=0.002), result
            assert result["tipDx"] < 3 and result["tip"] == str(expected)
            assert page.evaluate(STAMPS) == []
            measure(page)
            context.close()
    finally:
        server.should_exit = True
        thread.join(timeout=10)


def test_arc_for_zero_launched(browser, tmp_path):
    import socket, threading, time
    import uvicorn
    from pckit import clock, config
    from pckit.approvals import ApprovalStore
    from pckit.fake import FakePartnerCentral
    from went_live.db import Db
    from went_live.services import Services
    from went_live.web.app import create_app
    settings = config.Settings(key_file=None, profile=None, data_dir=tmp_path / "data", source_product="Went Live")
    settings.data_dir.mkdir(parents=True)
    fake = FakePartnerCentral(clock=clock.utcnow)
    services = Services(settings=settings, db=Db(settings.data_dir), store=ApprovalStore(settings.data_dir), mcp=None,
                        selling_client=fake.client("partnercentral-selling"), demo=True)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(services, port=port), host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.1)
    try:
        for width, height in ((1440, 900), (390, 844)):
            context = browser.new_context(viewport={"width": width, "height": height})
            page = context.new_page()
            page.goto(f"http://127.0.0.1:{port}/")
            assert launched(page) == 0
            result = page.evaluate(ARC)
            assert result["fraction"] == 0 and result["tipDx"] < 3 and result["tip"] == "0"
            span = page.evaluate(SPAN)
            assert abs(span["arcLeft"] - span["rowLeft"]) <= 3 and abs(span["arcRight"] - span["rowRight"]) <= 3, span
            context.close()
    finally:
        server.should_exit = True
        thread.join(timeout=10)


def test_showcase_has_no_catalog_chip_in_the_browser(browser, tmp_path):
    import socket, threading, time
    import uvicorn
    from pckit import config
    from went_live import demo
    from went_live.web.app import create_app
    settings = config.Settings(key_file=None, profile=None, data_dir=tmp_path / "data", source_product="Went Live")
    services = demo.build(settings, session_gap=0, showcase=True)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(services, port=port), host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.1)
    try:
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.goto(f"http://127.0.0.1:{port}/")
        assert page.get_by_test_id("chip-catalog").count() == 0
        assert "sandbox" not in page.locator("body").inner_text().lower()
        measure(page)
        context.close()
    finally:
        server.should_exit = True
        thread.join(timeout=10)
