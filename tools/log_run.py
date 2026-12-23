"""Run pytest on the given paths and append the result line to docs/TEST-LOG.md.
Usage: python tools/log_run.py <red|green> <piece> <pytest paths...>"""
import datetime
import subprocess
import sys
from pathlib import Path

kind, piece, paths = sys.argv[1], sys.argv[2], sys.argv[3:]
root = Path(__file__).resolve().parent.parent
out = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *paths], cwd=root,
                     capture_output=True, text=True)
last = [line for line in out.stdout.strip().splitlines() if line.strip()][-1]
stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
cmd = "pytest -q " + " ".join(paths)
with open(root / "docs" / "TEST-LOG.md", "a", encoding="utf-8") as fh:
    fh.write(f"\n- {stamp}. {piece}. {kind.upper()}. `{cmd}`: {last.strip('= ')}\n")
print(kind.upper(), piece, "->", last)
