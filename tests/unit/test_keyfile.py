"""The key file comes only from the environment, a stranger's machine is never asked about a game, and no file names a path of ours."""
import sys
from pathlib import Path

import pytest

from pckit import config

from went_live import cli, runtime

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))


def env_for(tmp_path, **extra):
    return {"PCKIT_DATA_DIR": str(tmp_path / "data"), **extra}


def test_the_key_file_is_taken_from_the_environment_and_from_nowhere_else(tmp_path, monkeypatch):
    stray = tmp_path / "a-key-in-a-usual-place.json"
    stray.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(config, "DEFAULT_KEY_FILE", stray, raising=False)     # a file in an old kit's usual place must not be used (kit 0.2.1 has none)
    assert runtime.settings_from_env(env_for(tmp_path)).key_file is None
    chosen = tmp_path / "mine.json"
    assert runtime.settings_from_env(env_for(tmp_path, PCKIT_KEY_FILE=str(chosen))).key_file == chosen


def test_serving_without_a_key_and_without_demo_says_in_words_what_to_do(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("PCKIT_KEY_FILE", raising=False)
    monkeypatch.setenv("PCKIT_DATA_DIR", str(tmp_path / "data"))
    assert cli.main(["serve", "--port", "8799"]) == 2
    err = capsys.readouterr().err
    assert "PCKIT_KEY_FILE" in err and "--demo" in err


def test_a_command_that_needs_aws_says_the_same_and_status_needs_no_key(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("PCKIT_KEY_FILE", raising=False)
    monkeypatch.setenv("PCKIT_DATA_DIR", str(tmp_path / "data"))
    assert cli.main(["meter"]) == 2
    assert "PCKIT_KEY_FILE" in capsys.readouterr().err
    assert cli.main(["status"]) == 0


def test_the_game_guard_of_the_gate_is_off_unless_an_environment_variable_turns_it_on():
    import gate
    assert gate.game_guard_on({}) is False
    assert gate.game_guard_on({"WENTLIVE_GAME_GUARD": "0"}) is False
    assert gate.game_guard_on({"WENTLIVE_GAME_GUARD": "1"}) is True


def test_no_file_in_the_repository_names_a_key_path_of_ours():
    needles = ["DEFAULT" + "_KEY_FILE", ".cloud" + "flare", "aws-pc-" + "sandbox"]
    for folder in ("src", "tools", "tests", "demo", "integrations", "docs"):
        for path in (ROOT / folder).rglob("*"):
            if path.name == "test_keyfile.py" or not path.is_file() or path.suffix not in (".py", ".md", ".ps1", ".sh", ".yaml", ".json", ".html", ".js") or "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for needle in needles:
                assert needle not in text, f"{path.relative_to(ROOT)} names {needle}"
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert all(needle not in readme for needle in needles)
