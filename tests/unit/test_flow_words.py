"""The flow diagram says exactly what Went Live does before and after the yes."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FLOW = (ROOT / "docs" / "diagrams" / "flow.mmd").read_text(encoding="utf-8")


def test_before_the_yes_no_partner_central_record_changes():
    assert "Before the yes: no Partner Central record changes" in FLOW
    assert "only reads" not in FLOW and "the only place anything is written" not in FLOW


def test_the_proof_upload_and_the_one_message_are_named():
    assert "our own S3 bucket" in FLOW and "change nothing" in FLOW


def test_the_stack_check_names_the_two_end_states_and_does_not_say_healthy():
    assert "CREATE_COMPLETE or UPDATE_COMPLETE" in FLOW and "healthy" not in FLOW


def test_the_after_the_yes_box_says_what_is_written():
    assert "After the yes: the Launched update is written" in FLOW
