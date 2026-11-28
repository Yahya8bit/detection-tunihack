import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DASHBOARD_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("DASHBOARD_API_KEY", raising=False)
    monkeypatch.delenv("DASHBOARD_SEED", raising=False)
    from fastapi.testclient import TestClient
    from dashboard.api import app
    return TestClient(app)


@pytest.fixture()
def fixture_request():
    import json

    def load(name):
        return json.loads((ROOT / "data" / "input" / "requests" / f"{name}.json").read_text(encoding="utf8"))
    return load
