"""The README works for a stranger on a machine with nothing installed."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README = (ROOT / "README.md").read_text(encoding="utf-8")


def test_the_readme_has_no_unfilled_marker():
    assert not re.search(r"\bTESTS_[A-Z]+\b|_HERE\b", README)


def test_the_commands_are_marked_for_windows_and_give_the_macos_and_linux_form():
    assert "for Windows" in README and ".venv/bin/python" in README and ".venv/bin/wentlive" in README
    assert "tools/gate.py" in README


def test_the_browser_install_step_and_the_memory_floor_are_stated():
    assert "playwright install chromium" in README
    assert "8 GB" in README and "skipped" in README


def test_the_install_starts_with_a_clone_and_the_key_comes_from_one_variable():
    assert "git clone https://github.com/Midknight56/went-live" in README
    assert "PCKIT_KEY_FILE" in README


def test_the_readme_links_no_file_that_is_not_in_the_repository():
    for path in re.findall(r"github\.com/Midknight56/went-live/(?:blob|tree)/main/([^)\s#]+)", README):
        assert (ROOT / path).exists(), path
