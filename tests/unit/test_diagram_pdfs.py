import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_both_diagrams_exist_as_one_page_pdf_files():
    for name in ("architecture", "flow"):
        data = (ROOT / "docs" / "pictures" / f"{name}.pdf").read_bytes()
        assert data.startswith(b"%PDF-") and len(data) > 20_000, name
        assert len(re.findall(rb"/Type\s*/Page(?![s\w])", data)) == 1, f"{name} must have one page"
