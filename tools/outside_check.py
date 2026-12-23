"""The outside check: do the tier numbers in tiers.yaml match AWS's own pages?

It reads two public AWS pages today (read only, no login, no write) and looks for the exact string AWS wrote for each number.
Each check ends in one of three ways, and none is ever dropped:
  matched  the page was read and the exact string is on it
  wrong    the page was read and the exact string is NOT on it
  refused  the page could not be read (it blocks scripts, or the network failed); the link and the HTTP code are kept
The result goes to docs/outside-check.json. Usage: python tools/outside_check.py"""
from __future__ import annotations

import datetime
import html
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TIERS = ROOT / "src" / "went_live" / "tiers.yaml"
OUT = ROOT / "docs" / "outside-check.json"
AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"


def expected() -> list[dict]:
    """The 5 strings, built from the numbers Went Live holds. AWS's page must say the same."""
    data = yaml.safe_load(TIERS.read_text(encoding="utf-8"))
    out = []
    for tier in data["tiers"]:
        out.append({"id": tier["name"].lower(), "number": f"{tier['launched']} launched, ${tier['total_mrr_usd']:,} a month",
                    "link": data["source"],
                    "expected": f"AWS {tier['name']} Tier - {tier['launched']} (Total MRR>=${tier['total_mrr_usd']:,})"})
    program = data["programs"][0]
    out.append({"id": "isv-launched", "number": f"{program['launched_in_12_months']} launched in 12 months", "link": program["source"],
                "expected": f"Minimum {program['launched_in_12_months']} launched opportunities (ACE or AWS Marketplace Private Offers) in past 12 months"})
    out.append({"id": "isv-qualified", "number": f"{program['qualified_in_12_months']} qualified in 12 months", "link": program["source"],
                "expected": f"Minimum {program['qualified_in_12_months']} qualified opportunities in ACE in past 12 months"})
    return out


def page_text(raw: str) -> str:
    raw = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.S | re.I)
    raw = re.sub(r"</?(b|i|u|em|strong|span|a|small|sup|sub|font|abbr)(\s[^>]*)?>", "", raw, flags=re.I)   # inline tags do not split a sentence
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw)).replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text)


def fetch(url: str) -> tuple[int, str]:
    """(HTTP code, page text). A code other than 200 comes with an empty text."""
    request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "text/html"})
    try:
        with urllib.request.urlopen(request, timeout=30) as reply:
            return reply.status, reply.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, ""
    except (OSError, ValueError):
        return 0, ""


def run(read=fetch, today: str | None = None) -> dict:
    today = today or datetime.date.today().isoformat()
    pages: dict[str, tuple[int, str]] = {}
    checks = []
    for item in expected():
        if item["link"] not in pages:
            code, raw = read(item["link"])
            pages[item["link"]] = (code, page_text(raw))
        code, text = pages[item["link"]]
        if code != 200 or not text:
            status = "refused"
        else:
            status = "matched" if item["expected"] in text else "wrong"
        checks.append(dict(item, status=status, http=code))
    count = lambda s: sum(1 for c in checks if c["status"] == s)
    return {"date": today, "what": "The 5 tier numbers in src/went_live/tiers.yaml against the exact strings on AWS's own pages, read live that day.",
            "total": len(checks), "matched": count("matched"), "refused": count("refused"), "wrong": count("wrong"), "checks": checks}


def main() -> int:
    result = run()
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for c in result["checks"]:
        print(f"{c['status']:8} HTTP {c['http']}  {c['expected']}")
    print(f"{result['matched']} matched, {result['refused']} refused, {result['wrong']} wrong, of {result['total']}. Written to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
