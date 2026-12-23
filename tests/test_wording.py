"""Public words: no dashes between words in docs and pages, no full account numbers in the repo."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def tracked(*suffixes):
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    return [ROOT / f for f in out if f.endswith(suffixes)]


def test_no_dash_between_words_in_docs_and_pages():
    bad = []
    for path in tracked(".md", ".html"):
        if path.name == "TEST-LOG.md":
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"\w\s[-\u2013\u2014]\s\w", line) or "\u2014" in line or "\u2013" in line:
                if "|" in line and set(line.strip()) <= set("|- "):
                    continue
                bad.append(f"{path.name}:{number}: {line.strip()[:80]}")
    assert bad == []


def test_only_made_up_twelve_digit_numbers_are_in_the_repo():
    allowed = {"123456789012", "210987654321", "111122223333", "314159265358", "135792468013", "246801357902",
               "987654321098", "123456789013"}
    found = set()
    for path in tracked(".py", ".md", ".json", ".yaml", ".ps1", ".sh", ".html"):
        found |= set(re.findall(r"(?<![\d-])\d{12}(?!\d)", path.read_text(encoding="utf-8")))
    assert found - allowed == set()
