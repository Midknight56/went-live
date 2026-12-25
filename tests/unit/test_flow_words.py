"""The flow drawing says exactly what Went Live does before and after the yes."""
from pathlib import Path

import html as _html
import re

ROOT = Path(__file__).resolve().parents[2]


def svg_text(path):
    """The words of an SVG drawing, in reading order, as one line."""
    text = Path(path).read_text(encoding="utf-8")
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.S)
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", text)))


FLOW = svg_text(ROOT / "docs" / "diagrams" / "flow.svg")


def test_before_the_yes_no_partner_central_record_changes():
    assert "Before the yes: no Partner Central record changes" in FLOW
    assert "only reads" not in FLOW and "the only place anything is written" not in FLOW


def test_the_one_message_that_changes_nothing_is_named():
    assert '"change nothing"' in FLOW and "with the proof file" in FLOW


def test_the_stack_check_does_not_say_healthy():
    assert "Did the stack end well?" in FLOW and "healthy" not in FLOW


def test_the_after_the_yes_box_says_what_is_written():
    assert "After the yes: the Launched update is written" in FLOW


def test_the_approval_point_is_there_and_the_button_is_called_ask_again():
    assert "APPROVAL POINT" in FLOW and "a named person decides" in FLOW
    assert "Ask again" in FLOW and "Edit" not in FLOW
