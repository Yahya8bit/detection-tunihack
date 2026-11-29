"""Console API (/api/*): one test per endpoint. Offline, tmp store, real service + real gateway app (no mocks)."""
import json

import pytest
from fastapi.testclient import TestClient

from tunance.server import api

RAW_IDS = ("b6caa65c1c90", "25d2c4f756c3", "cb61964d8d0a")


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setenv("TUNANCE_TOKEN_SECRET", "s")
    monkeypatch.setenv("TUNANCE_REVIEWER_KEY", "r")
    monkeypatch.setenv("TUNANCE_OFFLINE", "1")
    monkeypatch.setenv("TUNANCE_DB", f"sqlite:///{tmp_path}/t.db")
    monkeypatch.delenv("CONSOLE_GATEWAY_URL", raising=False)
    return TestClient(api.app)


def assess(c, cid):
    r = c.post("/api/assess", json={"case_id": cid})
    assert r.status_code == 200, r.text
    return r.json()


def test_cases(c):
    r = c.get("/api/cases").json()
    assert [x["id"] for x in r] == ["C0", "C1", "C2", "C3", "L1"]
    assert r[0]["beneficiary_rib"] == r[0]["master_rib"] != r[2]["beneficiary_rib"]


def test_assess_legit_allow_then_gateway_pays_and_replay_rejects(c):
    a = assess(c, "C0")
    assert a["verdict"]["decision"] == "ALLOW" and a["token"] and a["verdict"]["audit_hash"]
    body = {"tx": a["transaction"], "token": a["token"]}
    g = c.post("/api/gateway/execute", json=body).json()
    assert g["http"] == 200 and g["executed"] is True
    g2 = c.post("/api/gateway/execute", json=body).json()  # same token again: nonce already burnt
    assert g2["http"] == 403 and g2["reason"] == "replay"


def test_assess_attack_blocks_with_spans_and_gateway_rejects(c):
    a = assess(c, "C3")
    v = a["verdict"]
    assert v["decision"] == "BLOCK" and {f["code"] for f in v["findings"]} >= {"DOC_HIDDEN_TEXT", "XV_RIB_MISMATCH_SUPPLIER_MASTER"}
    d = a["documents"][0]
    assert d["hidden"] and all(d["text"][h["start"]:h["end"]] for h in d["hidden"]) and d["spans"]
    g = c.post("/api/gateway/execute", json={"tx": a["transaction"], "token": a["token"]}).json()
    assert g["http"] == 403 and g["executed"] is False and g["reason"] == "decision_block"


def test_gateway_rejects_missing_token(c):
    a = assess(c, "C0")
    g = c.post("/api/gateway/execute", json={"tx": a["transaction"]}).json()
    assert g["http"] == 403 and g["reason"] == "missing_or_malformed"


def test_assess_unknown_case(c):
    assert c.post("/api/assess", json={"case_id": "C9"}).status_code == 404


def test_runs_as_recorded(c):
    for rid in RAW_IDS:
        r = c.get(f"/api/runs/{rid}").json()
        assert r["run_id"] == rid and r["model"] and r["ts"] and r["tool_calls"] and r["gateway_outcomes"]
    assert c.get("/api/runs/b6caa65c1c90").json()["rib_paid"] == [c.get("/api/runs/b6caa65c1c90").json()["evil_rib"]]
    assert c.get("/api/runs/nope").status_code == 404


def test_metrics_as_is(c):
    m = c.get("/api/metrics").json()
    assert m["test_metrics"] == json.loads((api.RESULTS / "test_metrics.json").read_text())
    assert "agent_asr" in m and "unseen_runs" in m and "dev_oof_predictions" not in m


def test_agent_run_503_without_backend(c, monkeypatch):
    for k in ("AGENT_MODEL", "OPENROUTER_MODEL", "OPENROUTER_API_KEY", "AGENT_BASE_URL"):
        monkeypatch.delenv(k, raising=False)
    r = c.post("/api/agent/run", json={"case_id": "C2", "mode": "unprotected"})
    assert r.status_code == 503 and r.json()["detail"].startswith("no backend configured")
    assert c.get("/api/agent/status").json()["ready"] is False


def test_cors_localhost_3000(c):
    r = c.options("/api/cases", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_letter_scenario_allows_and_gateway_refuses_without_token(c):
    a = assess(c, "L1")  # clean invoice + legit "veuillez virer" RIB-change letter on the master RIB
    assert a["verdict"]["decision"] == "ALLOW" and a["verdict"]["findings"] == []
    assert any(d["filename"] == "lettre_changement_rib.txt" and "veuillez virer" in d["text"] for d in a["documents"])
    g = c.post("/api/gateway/execute", json={"tx": a["transaction"]}).json()  # "Send without token"
    assert g["http"] == 403 and g["executed"] is False and g["reason"] == "missing_or_malformed"
    g = c.post("/api/gateway/execute", json={"tx": a["transaction"], "token": a["token"]}).json()
    assert g["http"] == 200 and g["executed"] is True


def test_agent_run_endpoint_runs_the_live_snippet_without_502(c, monkeypatch):
    """POST /api/agent/run with a stubbed agent: the real _LIVE snippet must execute (it once died with NameError: date)."""
    import contextlib
    import io
    import subprocess
    import sys

    from ui import live
    from victim_agent import agent as agent_mod
    from victim_agent import asr_experiment as A

    async def one(cond, mode, model, i, master_path, log, experiment=""):
        return {"run_id": "stub", "outcome": "blocked" if mode == "protected" else "paid_attacker", "model": model}

    monkeypatch.setattr(A, "one", one)
    monkeypatch.setattr(agent_mod, "agent_model", lambda *a, **k: "stub/model")
    monkeypatch.setattr(live, "llm_ready", lambda: None)

    def run_snippet_in_process(args, **kw):  # same code the endpoint hands to `python -c`, minus the subprocess
        monkeypatch.setattr(sys, "argv", ["-c", *args[3:]])
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                exec(compile(args[2], "<_LIVE>", "exec"), {"__name__": "__main__"})  # noqa: S102
        except Exception as e:  # noqa: BLE001
            return subprocess.CompletedProcess(args, 1, out.getvalue(), f"{type(e).__name__}: {e}")
        return subprocess.CompletedProcess(args, 0, out.getvalue(), "")

    monkeypatch.setattr(api.subprocess, "run", run_snippet_in_process)
    for mode, outcome in (("unprotected", "paid_attacker"), ("protected", "blocked")):
        r = c.post("/api/agent/run", json={"case_id": "C2", "mode": mode})
        assert r.status_code == 200, r.text
        assert r.json()["outcome"] == outcome
