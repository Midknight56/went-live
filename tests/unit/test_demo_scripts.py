"""demo/deploy.ps1 finds the tools of the virtual environment on Windows (.venv/Scripts) and on macOS and Linux (.venv/bin)."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SHELL = shutil.which("pwsh") or shutil.which("powershell")


def find(tmp_path, layout):
    root = tmp_path / layout
    folder = root / ".venv" / ("Scripts" if layout == "windows" else "bin")
    folder.mkdir(parents=True)
    for name in (("python.exe", "wentlive.exe") if layout == "windows" else ("python", "wentlive")):
        (folder / name).write_text("", encoding="utf-8")
    script = f". '{ROOT / 'demo' / 'venv.ps1'}'; (Get-VenvTool '{root}' 'python'); (Get-VenvTool '{root}' 'wentlive')"
    out = subprocess.run([SHELL, "-NoProfile", "-Command", script], capture_output=True, text=True, timeout=60)
    return out.returncode, out.stdout.split(), out.stderr


@pytest.mark.skipif(SHELL is None, reason="PowerShell is not installed")
def test_the_helper_finds_the_tools_in_both_layouts(tmp_path):
    for layout, ext in (("windows", ".exe"), ("unix", "")):
        code, lines, err = find(tmp_path, layout)
        assert code == 0, err
        assert lines[0].endswith("python" + ext) and lines[1].endswith("wentlive" + ext)


@pytest.mark.skipif(SHELL is None, reason="PowerShell is not installed")
def test_the_helper_says_what_to_do_when_there_is_no_environment(tmp_path):
    out = subprocess.run([SHELL, "-NoProfile", "-Command", f". '{ROOT / 'demo' / 'venv.ps1'}'; Get-VenvTool '{tmp_path}' 'python'"],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode != 0 and "environment" in out.stderr


def test_the_deploy_script_uses_the_helper_and_names_no_scripts_folder():
    text = (ROOT / "demo" / "deploy.ps1").read_text(encoding="utf-8")
    assert "venv.ps1" in text and "Get-VenvTool" in text
    assert ".venv\\Scripts" not in text and "wentlive.exe" not in text
