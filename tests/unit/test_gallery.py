import json
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GALLERY = ROOT / "docs" / "pictures" / "gallery"
CAPTIONS = json.loads((GALLERY / "captions.json").read_text(encoding="utf-8"))


def test_every_gallery_picture_is_1500_by_1000_and_has_a_caption():
    files = sorted(p.stem for p in GALLERY.glob("*.png"))
    assert files == sorted(CAPTIONS) and 9 <= len(files) <= 15
    for name in files:
        data = (GALLERY / f"{name}.png").read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        assert struct.unpack(">II", data[16:24]) == (1500, 1000), name
        assert len(data) < 3_000_000, name


def test_every_caption_is_140_characters_or_less_and_12_words_or_more_with_no_label_word_and_no_dash():
    for name, text in CAPTIONS.items():
        assert len(text) <= 140, (name, len(text))
        assert len(text.split()) >= 12, name
        assert not re.search(r"\b(demo|sample|stand.?in|simulated|fake|sandbox|fictional|synthetic|invented)\b", text, re.I), name
        assert not re.search(r"\w\s[-\u2013\u2014]\s\w", text), name


def test_picture_one_is_the_opening_card():
    assert sorted(CAPTIONS)[0] == "01-opening"
