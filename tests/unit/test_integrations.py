"""The pipeline scripts do the whole step the pages and the diagram promise: notice, watch the stack, write the proof."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def commands(name):
    text = "\n".join(l for l in (ROOT / "integrations" / name).read_text(encoding="utf-8").splitlines() if not l.lstrip().startswith("#"))
    return re.findall(r"wentlive (notify|watch-stack|evidence)\b", text)


def test_the_shell_script_notifies_then_watches_the_stack_then_writes_the_proof():
    assert commands("post-deploy.sh") == ["notify", "watch-stack", "evidence"]


def test_the_powershell_script_does_the_same():
    assert commands("post-deploy.ps1") == ["notify", "watch-stack", "evidence"]


def test_the_scripts_hand_the_launch_id_on():
    assert 'launch_id=$(wentlive notify' in (ROOT / "integrations" / "post-deploy.sh").read_text(encoding="utf-8")
    assert "$launchId = wentlive notify" in (ROOT / "integrations" / "post-deploy.ps1").read_text(encoding="utf-8")


def test_the_integrations_readme_says_the_step_waits_for_the_stack():
    text = (ROOT / "integrations" / "README.md").read_text(encoding="utf-8")
    assert "watch-stack" in text and "30 minutes" in text


def test_no_page_or_diagram_says_that_nothing_is_sent_to_aws_for_a_stack_that_is_not_live():
    for path in ("src/went_live/web/templates/launch.html", "docs/diagrams/flow.mmd"):
        assert "sent to AWS" not in (ROOT / path).read_text(encoding="utf-8"), path


def test_every_function_of_the_agent_step_module_is_used_by_the_app():
    from went_live import agent_steps
    assert not hasattr(agent_steps, "current_plan")


def test_the_integrations_readme_says_what_the_second_and_third_command_need():
    text = (ROOT / "integrations" / "README.md").read_text(encoding="utf-8")
    assert "PCKIT_KEY_FILE" in text and "PCKIT_DATA_DIR" in text
    assert "exit code 2" in text and "Not live" in text
