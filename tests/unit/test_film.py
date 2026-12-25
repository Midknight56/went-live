"""The film files: captions, shot list, story file. Prepared now, filmed later (the real Sandbox refuses Launched)."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

FILM = ROOT / "docs" / "film"
LABEL_WORDS = re.compile(r"\b(invented|sample|stand.?in|demo|fictional|simulated|test|tests|made.?up|fake)\b", re.I)
NOT_REAL = r"\b(invented|made.?up|fictional|synthetic|fake|dummy|mock|placeholder|imaginary|example data|sample data)\b"


def words(text):
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"['’]", "", text.lower())).split()


def cues():
    out = []
    for block in re.split(r"\r?\n\r?\n", (FILM / "went-live.srt").read_text(encoding="utf-8-sig").strip()):
        lines = [x for x in block.splitlines() if x.strip()]
        m = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", lines[1])
        g = [int(x) for x in m.groups()]
        out.append({"n": int(lines[0]), "start": g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000,
                    "end": g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000, "text": " ".join(lines[2:])})
    return out


def shots():
    return json.loads((FILM / "shots.json").read_text(encoding="utf-8"))


def story():
    return json.loads((ROOT / "docs" / "story.json").read_text(encoding="utf-8"))


def stream():
    out = []
    for c in cues():
        out += [(c["start"], w) for w in words(c["text"])]
    return out


def said_at(phrase):
    p, s = words(phrase), stream()
    return next((s[i][0] for i in range(len(s) - len(p) + 1) if [x[1] for x in s[i:i + len(p)]] == p), None)


def seconds(text):
    m, s = text.split(":")
    return int(m) * 60 + float(s)


# ---- captions ----

def test_captions_run_in_order_without_overlap_and_fit_the_length():
    rows = cues()
    assert [c["n"] for c in rows] == list(range(1, len(rows) + 1))
    assert rows[0]["start"] == 0
    for a, b in zip(rows, rows[1:]):
        assert a["end"] <= b["start"] and a["start"] < a["end"]
    end = rows[-1]["end"]
    assert 150 <= end <= 171, f"the film runs {end:.1f} s: aim for 2:30 to 2:50, never past 3:00"


def test_each_caption_can_be_spoken_in_its_time():
    for c in cues():
        n, secs = len(c["text"].split()), c["end"] - c["start"]
        assert n <= 16, f"caption {c['n']} has {n} words"
        assert secs >= 3.0, f"caption {c['n']} shows for {secs:.1f} s"
        assert n / secs <= 3.1, f"caption {c['n']}: {n} words in {secs:.1f} s is too fast for a voice"


def test_captions_hold_no_label_word_no_dash_and_no_link():
    for c in cues():
        assert not LABEL_WORDS.search(c["text"]), f"caption {c['n']}: {c['text']}"
        assert not re.search(r"\w\s[-\u2013\u2014]\s\w|\w[\u2013\u2014]\w", c["text"]), f"caption {c['n']} has a dash"
        assert "http" not in c["text"] and "[" not in c["text"]


def test_the_film_opens_on_who_it_is_for_and_the_true_story():
    s = story()
    assert said_at(s["said"]["who"]) is not None and said_at(s["said"]["who"]) <= 10
    assert said_at(s["said"]["problem"]) is not None and said_at(s["said"]["problem"]) <= 20
    assert said_at(s["said"]["why"]) is not None and said_at(s["said"]["why"]) <= 20
    story_at = said_at("One AWS Premier Tier Partner told AWS its story")
    assert story_at is not None and story_at <= 20, "the true story starts inside the first 20 seconds"


# ---- story file ----

def test_the_story_file_holds_times_that_the_captions_give():
    s = story()
    end = cues()[-1]["end"]
    place = s["place"]
    assert len({p["thing"].lower() for p in place}) >= 5
    times = [seconds(p["at"]) for p in place]
    assert times == sorted(times) and all(0 <= t < end for t in times)
    use = [seconds(u["at"]) for u in s["full_use"]]
    assert len(use) >= 4 and use == sorted(use) and all(0 <= t < end for t in use)
    starts = {round(c["start"], 1) for c in cues()}
    for t in times + use:
        assert round(t, 1) in starts, f"{t} s is not the start of a caption"


def test_the_story_file_names_real_data_with_no_label_word():
    d = story()["real_data"]
    assert not re.search(NOT_REAL, d["what"], re.I)
    assert re.match(r"owner, .*\d", d["source"]) or d["source"].startswith("http")
    assert story()["true_story"]["kind"] == "public"


def test_the_outside_check_in_the_story_file_is_the_one_in_the_results_file():
    """Caption 30 says a number. That number is what the live check wrote, wrong ones included."""
    result = json.loads((ROOT / "docs" / "outside-check.json").read_text(encoding="utf-8"))
    c = story()["outside_check"]
    for key in ("total", "matched", "refused", "wrong"):
        assert c[key] == result[key], key
    assert c["total"] == c["matched"] + c["refused"] + c["wrong"] >= 5
    assert c["proof"] == "docs/outside-check.json"
    assert said_at(c["said"]) is not None
    caption = next(x["text"] for x in cues() if x["text"] == c["said"])
    assert str(result["matched"]) in caption or c["wrong"] == 0 and result["matched"] == result["total"]


def test_no_other_company_is_named_or_shown_in_the_film():
    """The contest bans third party marks in the video. Only AWS's own pages, as AWS shows them."""
    words = " ".join(c["text"] for c in cues())
    assert not re.search(r"opsguru|hubspot|fours", words, re.I)
    pages = {"https://aws.amazon.com/partners/services-tiers/", "https://aws.amazon.com/partners/success/opsguru-fours-case-study/"}
    for s in shots()["shots"]:
        text = json.dumps({k: v for k, v in s.items() if k != "url"})
        assert not re.search(r"opsguru|hubspot|fours", text, re.I), s["id"]
        if s["url"].startswith("http"):
            assert s["url"] in pages, s["id"]
        if "case-study" in s["url"]:       # AWS's own story page: every other company's name is covered and its logo hidden
            assert "covered" in s["screen"] and "blurred" in s["screen"], s["id"]


# ---- shot list ----

WORLDS = ("real", "synthetic", "public")
REFILM = {"S11", "S12", "S13", "S14", "S16b"}


def test_each_shot_has_a_screen_a_world_and_data():
    for s in shots()["shots"]:
        assert s["screen"] and s["data"] and s["url"] and s["actions"]
        assert s["world"] in WORLDS
        assert s["state"] in ("none", "board_ready", "noticed", "ready", "asked", "launched", "board_after")
        assert isinstance(s["refilm_if_aws_opens"], bool)


def test_every_shot_that_shows_a_launched_stage_is_synthetic_and_marked_for_refilming():
    marked = {s["id"] for s in shots()["shots"] if s["refilm_if_aws_opens"]}
    assert marked == REFILM
    for s in shots()["shots"]:
        if s["state"] in ("launched", "board_after"):
            assert s["world"] == "synthetic" and s["refilm_if_aws_opens"], f"{s['id']} shows a Launched stage the real service refuses"
        if s["refilm_if_aws_opens"]:
            assert "REFILM" in s["data"]
        if s["world"] == "real":
            assert not s["refilm_if_aws_opens"]


def test_the_real_shots_are_one_block_with_a_caption_that_opens_it_and_one_that_closes_it():
    rows = shots()["shots"]
    worlds = [s["world"] for s in rows if s["world"] != "public"]
    first = worlds.index("real")
    last = len(worlds) - 1 - worlds[::-1].index("real")
    assert set(worlds[first:last + 1]) == {"real"}, "the real shots are not one block"
    real = [s for s in rows if s["world"] == "real"]
    by_n = {c["n"]: c["text"] for c in cues()}
    assert "real stack in our own AWS account" in by_n[real[0]["cues"][0]]
    after = rows[rows.index(real[-1]) + 1]
    assert after["world"] == "synthetic" and "already has its solution" in by_n[after["cues"][0]]


def test_no_caption_over_a_synthetic_shot_says_real_or_live_or_that_aws_answered():
    by_n = {c["n"]: c["text"] for c in cues()}
    banned = re.compile(r"\breal\b|\bsynthetic\b|\blive\b|\bwent live\b|\bAWS\b[^.]{0,20}\b(answer\w*|took|accept\w*|refus\w*|lock\w*|match\w*|confirm\w*)\b|\bthe agent (says|said|answer\w*)\b", re.I)
    for s in shots()["shots"]:
        if s["world"] != "synthetic":
            continue
        for n in range(s["cues"][0], s["cues"][1] + 1):
            text = by_n[n].replace("Not live", "").replace("Went Live", "")
            assert not banned.search(text), f"caption {n} over synthetic shot {s['id']}: {by_n[n]}"


def test_every_caption_line_belongs_to_one_shot_in_order():
    data, rows = shots(), cues()
    covered = []
    for s in data["shots"]:
        a, b = s["cues"]
        assert a <= b
        covered += list(range(a, b + 1))
    assert covered == [c["n"] for c in rows]


def test_the_camera_shows_the_whole_screen_first_and_zooms_once():
    for s in shots()["shots"]:
        zooms = [a for a in s["actions"] if "zoom" in a]
        assert len(zooms) <= 1, f"{s['id']} zooms {len(zooms)} times"
        assert "zoom" not in s["actions"][0], f"{s['id']} starts zoomed in"
        for z in zooms:
            assert 1.1 <= z["scale"] <= 1.6
        waits = [a["wait"] for a in s["actions"] if "wait" in a]
        assert waits and waits[0] >= (0.5 if s["world"] == "public" else 1.0), f"{s['id']} does not hold the whole screen first"


def test_the_shot_list_file_names_every_shot_and_says_what_waits():
    text = (FILM / "SHOTLIST.md").read_text(encoding="utf-8")
    for s in shots()["shots"]:
        assert f"| {s['id']} |" in text
    assert text.count("REFILM") >= 5 and "## One world" in text
    assert not re.search(r"\w\s[\u2013\u2014]\s\w", text)
