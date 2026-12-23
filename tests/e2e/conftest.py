"""Browser tests. Headless, muted, one run at a time, and only when the PC has memory to spare."""
import ctypes
import msvcrt
import os
import socket
import tempfile
import threading
import time
from pathlib import Path

import pytest
import uvicorn

from pckit import config
from went_live import demo
from went_live.web.app import create_app

FREE_MEMORY_FLOOR_GB = 8
VIEWPORTS = {"laptop": (1366, 768), "desktop": (1920, 1080), "phone": (390, 844)}


class _Memory(ctypes.Structure):
    _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                ("free", ctypes.c_ulonglong), ("total_page", ctypes.c_ulonglong), ("free_page", ctypes.c_ulonglong),
                ("total_virtual", ctypes.c_ulonglong), ("free_virtual", ctypes.c_ulonglong), ("extended", ctypes.c_ulonglong)]


def free_memory_gb() -> float:
    info = _Memory()
    info.length = ctypes.sizeof(_Memory)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info))
    return info.free / 1024 ** 3


@pytest.fixture(scope="session")
def browser():
    free = free_memory_gb()
    if free < FREE_MEMORY_FLOOR_GB:
        pytest.skip(f"Only {free:.1f} GB of memory is free. The floor is {FREE_MEMORY_FLOOR_GB} GB.")
    lock = open(Path(tempfile.gettempdir()) / "wentlive-playwright.lock", "a+")
    deadline = time.time() + 600
    while True:
        try:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            break
        except OSError:
            if time.time() > deadline:
                pytest.fail("Another browser test run held the lock for 10 minutes.")
            time.sleep(2)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--mute-audio"])
        yield b
        b.close()
    lock.seek(0)
    msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
    lock.close()


class Site:
    def __init__(self, services, base):
        self.services, self.base = services, base

    def launch(self, word):
        names = {s["Id"]: s["Customer"]["Account"]["CompanyName"]
                 for s in self.services.selling_client.list_opportunities(Catalog="Sandbox")["OpportunitySummaries"]}
        for row in self.services.db.list():
            if word in names[row["opportunity_id"]]:
                return row
        raise AssertionError(word)


@pytest.fixture
def site(tmp_path):
    settings = config.Settings(key_file=None, profile=None, data_dir=tmp_path / "data", source_product="Went Live")
    services = demo.build(settings, session_gap=0)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(services, port=port), host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    yield Site(services, f"http://127.0.0.1:{port}")
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture
def open_page(browser, site):
    """Open a page at a viewport. Any console error or page error fails the test."""
    problems, contexts, allow = [], [], {"404": False}

    def opener(path="/", viewport="desktop"):
        width, height = VIEWPORTS[viewport]
        context = browser.new_context(viewport={"width": width, "height": height})
        contexts.append(context)
        page = context.new_page()
        def on_console(m):
            if m.type == "error" and not (allow["404"] and "404" in m.text):
                problems.append(m.text)
        page.on("console", on_console)
        page.on("pageerror", lambda e: problems.append(str(e)))
        page.goto(site.base + path)
        return page

    opener.allow_404 = lambda: allow.update({"404": True})
    yield opener
    for c in contexts:
        c.close()
    assert problems == [], f"The page logged errors: {problems}"


MEASURE = """
() => {
  const wanted = 'button, .btn, input, textarea, a.tile, .crumbs a, .foot-link';
  const items = [...document.querySelectorAll(wanted)].filter(e => e.offsetParent !== null && !e.closest('[hidden]'));
  const fails = [];
  const name = e => (e.getAttribute('data-testid') || e.id || e.textContent.trim().slice(0, 24) || e.tagName);
  const w = window.innerWidth;
  const rects = items.map(e => ({ e, r: e.getBoundingClientRect() }));
  for (const { e, r } of rects) {
    const cs = getComputedStyle(e);
    if (e.matches('button, .btn, input, textarea')) {
      for (const side of ['Top', 'Right', 'Bottom', 'Left']) {
        if (parseFloat(cs['padding' + side]) < 8) fails.push(name(e) + ': padding ' + side + ' is under 8px');
      }
    }
    if (e.scrollWidth > e.clientWidth + 1 && !e.matches('input, textarea')) fails.push(name(e) + ': text is wider than the control');
    if (r.left < 15.5) fails.push(name(e) + ': ' + r.left.toFixed(1) + 'px from the left edge');
    if (r.right > w - 15.5) fails.push(name(e) + ': ' + (w - r.right).toFixed(1) + 'px from the right edge');
  }
  for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) {
    const a = rects[i].r, b = rects[j].r;
    const dx = Math.max(0, a.left - b.right, b.left - a.right);
    const dy = Math.max(0, a.top - b.bottom, b.top - a.bottom);
    const gap = Math.hypot(dx, dy);
    if (gap < 11.5) fails.push(name(rects[i].e) + ' and ' + name(rects[j].e) + ' are ' + gap.toFixed(1) + 'px apart');
  }
  if (document.documentElement.scrollWidth > w + 1) fails.push('the page scrolls sideways');
  return { count: items.length, fails };
}
"""


AUDIT = """
() => {
  const fails = [];
  const vis = e => e.offsetParent !== null && !e.closest('[hidden]');
  const name = e => (e.getAttribute('data-testid') || e.id || e.textContent.trim().slice(0, 24) || e.tagName);
  // text cut or pushed outside its box
  for (const e of document.querySelectorAll('h1,h2,h3,td,th,li,p,dd,dt,figcaption,.btn,button,a,label,span')) {
    if (!vis(e)) continue;
    const cs = getComputedStyle(e);
    if (cs.display === 'inline') continue;
    if (e.scrollWidth > e.clientWidth + 1 && !['auto', 'scroll'].includes(cs.overflowX) && !e.closest('.table-wrap')) fails.push('cut text in ' + name(e));
  }
  // a field name may break only after a dot
  for (const span of document.querySelectorAll('.path')) {
    if (!vis(span)) continue;
    const node = [...span.childNodes].filter(n => n.nodeType === 3);
    for (const t of node) {
      const parts = t.data.match(/[^.]+\\.?/g) || [];
      let at = 0;
      for (const part of parts) {
        const r = document.createRange();
        r.setStart(t, at); r.setEnd(t, at + part.length); at += part.length;
        const tops = new Set([...r.getClientRects()].map(x => Math.round(x.top)));
        if (tops.size > 1) fails.push('field name cut inside "' + part + '" in "' + span.textContent + '"');
      }
    }
  }
  // a value in a table cell or a list row must not break inside one word, one date or one masked account number
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())) {
    const host = node.parentElement;
    if (!host || !vis(host) || !host.closest('td, li, dd') || host.closest('.path, script, style')) continue;
    const re = /\\S+/g;
    let m;
    while ((m = re.exec(node.data))) {
      if (m[0].length > 40) continue;
      const r = document.createRange();
      r.setStart(node, m.index); r.setEnd(node, m.index + m[0].length);
      const tops = new Set([...r.getClientRects()].map(x => Math.round(x.top)));
      if (tops.size > 1) fails.push('value cut inside "' + m[0] + '" in ' + name(host.closest('td, li, dd')));
    }
  }
  return fails;
}
"""

TARGETS = """
() => {
  const fails = [];
  const sel = 'button, .btn, input, textarea, a.tile, .crumbs a, .foot-link, .brand, summary';
  for (const e of document.querySelectorAll(sel)) {
    if (e.offsetParent === null || e.closest('[hidden]')) continue;
    const r = e.getBoundingClientRect();
    if (r.height < 43.5 || r.width < 43.5) fails.push((e.getAttribute('data-testid') || e.textContent.trim().slice(0, 24) || e.tagName) + ' is ' + Math.round(r.width) + 'x' + Math.round(r.height) + 'px');
  }
  return fails;
}
"""


def measure(page, allow_empty=False):
    audit = page.evaluate(AUDIT)
    assert audit == [], audit
    if page.viewport_size["width"] <= 500:
        targets = page.evaluate(TARGETS)
        assert targets == [], f"touch targets under 44px: {targets}"
    result = page.evaluate(MEASURE)
    assert allow_empty or result["count"] > 0, "no controls were measured"
    assert result["fails"] == [], result["fails"]
