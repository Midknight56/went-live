"""The gate: lint, unit, contract on the stand in, browser tests, then the live smoke if a key exists.

Usage: python tools/gate.py [--no-live] [--only unit|contract|e2e]"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def step(name: str, cmd: list[str]) -> bool:
    print(f"\n== {name}", flush=True)
    code = subprocess.run(cmd, cwd=ROOT).returncode
    print(f"== {name}: {'ok' if code == 0 else 'FAILED'}", flush=True)
    return code == 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-live", action="store_true")
    parser.add_argument("--only", choices=("unit", "contract", "e2e"))
    args = parser.parse_args()
    steps = [("lint", [PY, "-m", "compileall", "-q", "src", "tools", "tests"]),
             ("unit", [PY, "-m", "pytest", "-q", "tests/unit", "tests/test_wording.py"]),
             ("contract on the stand in", [PY, "-m", "pytest", "-q", "tests/contract"]),
             ("browser tests", [PY, "-m", "pytest", "-q", "tests/e2e"])]
    if args.only:
        steps = [s for s in steps if s[0].startswith(args.only) or (args.only == "e2e" and s[0] == "browser tests")]
    ok = True
    for name, cmd in steps:
        if not step(name, cmd):
            ok = False
            break
    if ok and not args.only and not args.no_live:
        from went_live import runtime
        key = runtime.key_file()
        if key is not None and key.exists():
            ok = step("live smoke", [PY, "tools/live_smoke.py"])
        else:
            print("\n== live smoke: skipped. Set PCKIT_KEY_FILE to the path of a Sandbox key file to run it.")
    print("\nGATE:", "GREEN" if ok else "RED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
