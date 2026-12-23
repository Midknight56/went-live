"""The outside check: the 5 numbers in tiers.yaml against AWS's own pages, read live by tools/outside_check.py.
These tests never go to the internet: the page reader is replaced."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

TIERS_PAGE = ("AWS Select Tier - 3 (Total MRR>=$1,500) AWS Advanced Tier - 20 (Total MRR>=$10,000) "
              "AWS Premier Tier - 50 (Total MRR>=$50,000)")
ISV_PAGE = ("Minimum 5 launched opportunities (ACE or AWS Marketplace Private Offers) in past 12 months (not FVO) "
            "Minimum 15 qualified opportunities in ACE in past 12 months (not FVO)")


def reader(pages):
    def read(url):
        value = pages[url]
        if isinstance(value, int):
            return value, ""
        return 200, value
    return read


def test_the_five_expected_strings_are_built_from_tiers_yaml():
    import outside_check
    checks = outside_check.expected()
    assert len(checks) == 5
    assert [c["id"] for c in checks] == ["select", "advanced", "premier", "isv-launched", "isv-qualified"]
    assert checks[0]["expected"] == "AWS Select Tier - 3 (Total MRR>=$1,500)"
    assert checks[3]["expected"].startswith("Minimum 5 launched opportunities")
    assert checks[4]["expected"].startswith("Minimum 15 qualified opportunities")
    assert all(c["link"].startswith("https://aws.amazon.com/") for c in checks)


def test_every_string_found_is_a_match():
    import outside_check
    pages = {"https://aws.amazon.com/partners/services-tiers/": TIERS_PAGE,
             "https://aws.amazon.com/partners/programs/isv-accelerate/": ISV_PAGE}
    result = outside_check.run(reader(pages), today="2026-12-22")
    assert (result["total"], result["matched"], result["refused"], result["wrong"]) == (5, 5, 0, 0)
    assert result["date"] == "2026-12-22"


def test_a_string_that_is_not_on_the_page_is_wrong_and_stays_in_the_file():
    import outside_check
    pages = {"https://aws.amazon.com/partners/services-tiers/": TIERS_PAGE.replace("Advanced Tier - 20", "Advanced Tier - 25"),
             "https://aws.amazon.com/partners/programs/isv-accelerate/": ISV_PAGE}
    result = outside_check.run(reader(pages), today="2026-12-22")
    assert (result["matched"], result["wrong"]) == (4, 1)
    wrong = [c for c in result["checks"] if c["status"] == "wrong"]
    assert [c["id"] for c in wrong] == ["advanced"] and wrong[0]["expected"]


def test_a_page_that_blocks_scripts_is_refused_and_named():
    import outside_check
    pages = {"https://aws.amazon.com/partners/services-tiers/": 403,
             "https://aws.amazon.com/partners/programs/isv-accelerate/": ISV_PAGE}
    result = outside_check.run(reader(pages), today="2026-12-22")
    assert (result["matched"], result["refused"], result["wrong"]) == (2, 3, 0)
    assert result["total"] == 5
    refused = {c["link"] for c in result["checks"] if c["status"] == "refused"}
    assert refused == {"https://aws.amazon.com/partners/services-tiers/"}
    assert all(c["http"] == 403 for c in result["checks"] if c["status"] == "refused")


def test_the_page_text_is_read_like_a_person_reads_it():
    import outside_check
    html = "<html><script>var x=1</script><p>AWS Select Tier -&nbsp;3 (Total <b>MRR&gt;=$1,500</b>)</p></html>"
    assert "AWS Select Tier - 3 (Total MRR>=$1,500)" in outside_check.page_text(html)


def test_the_results_file_adds_up():
    path = ROOT / "docs" / "outside-check.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["total"] == data["matched"] + data["refused"] + data["wrong"] == len(data["checks"]) == 5
    assert {c["status"] for c in data["checks"]} <= {"matched", "refused", "wrong"}
    assert all(c["link"].startswith("https://aws.amazon.com/") and c["expected"] for c in data["checks"])
    assert data["date"] == "2026-12-22" or data["date"] > "2026-12-21"
