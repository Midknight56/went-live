import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_the_cover_is_1500_by_1000():
    data = (ROOT / "docs" / "pictures" / "cover.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", data[16:24])
    assert (width, height) == (1500, 1000)


def test_the_cover_page_says_the_name_and_one_line_with_no_label_word():
    source = (ROOT / "tools" / "make_cover.py").read_text(encoding="utf-8")
    shown = re.sub(r"<[^>]+>", " ", source.split('HTML = """')[1].split('"""')[0])
    assert "Went Live" in shown and "Launched" in shown
    assert not re.search(r"\b(demo|sample|stand.?in|simulated|fake|sandbox|fictional)\b", shown, re.I)
