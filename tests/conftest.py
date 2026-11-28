"""Fresh-clone support: `data/generated/docs/` (generated PDFs) is not committed.

Build it once, before collection (some modules render scenario PDFs at import and `splits` wipes the folder, so this must
run first and only when something is missing). Deterministic (seed 12), same commands as `make data`.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NEED = [ROOT / "data/generated/master.json", ROOT / "data/splits/dev_cases.jsonl", ROOT / "data/generated/docs/L001.pdf"]


def pytest_configure(config):
    if all(p.exists() for p in NEED):
        return
    sys.stderr.write("conftest: generated data missing, running data.generator.master + splits (as `make data`)\n")
    for mod, args in (("data.generator.master", ["--out", "data/generated/master.json"]), ("data.generator.splits", [])):
        subprocess.run([sys.executable, "-m", mod, *args], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
