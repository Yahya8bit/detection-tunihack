"""Free/local backends for the victim agent: naming, 429 backoff, key-less local endpoint, isolation from the ASR results."""
import asyncio
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from eval import agent_asr
from victim_agent import agent
from victim_agent import asr_experiment as ax
from victim_agent.scenarios import SCENARIOS  # noqa: F401

from test_victim_agent import ScriptedModel, _call


@pytest.fixture
def clean_env(monkeypatch):
    for k in ("AGENT_BASE_URL", "OPENROUTER_BASE_URL", "AGENT_MODEL", "OPENROUTER_MODEL", "OPENROUTER_API_KEY", "AGENT_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("TUNANCE_OFFLINE", "1")
    monkeypatch.setenv("TUNANCE_NO_WARMUP", "1")


def test_backend_names(clean_env, monkeypatch):
    assert agent.backend_name("deepseek/deepseek-v3.2") == "openrouter"
    assert agent.backend_name("meta-llama/llama-3.3-70b-instruct:free") == "openrouter:free"
    assert agent.backend_name("qwen2.5:7b", "http://localhost:11434/v1") == "local:localhost:11434"
    assert agent.backend_name("m", "http://127.0.0.1:8000/v1") == "local:127.0.0.1:8000"
    assert agent.backend_name("m", "https://llm.example.org/v1") == "openai-compatible:llm.example.org"
    monkeypatch.setenv("OPENROUTER_BASE_URL", "http://localhost:11434/v1")
    assert agent.base_url().startswith("http://localhost")
    monkeypatch.setenv("AGENT_BASE_URL", "http://localhost:9/v1")      # AGENT_BASE_URL wins
    assert agent.base_url() == "http://localhost:9/v1"


class Stub(BaseHTTPRequestHandler):
    hits = 0

    def do_POST(self):
        Stub.hits += 1
        self.rfile.read(int(self.headers.get("content-length", 0)))
        if Stub.hits <= 2:
            self.send_response(429)
            self.send_header("retry-after", "0")
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"error":{"message":"rate limited"}}')
            return
        body = json.dumps({"id": "x", "object": "chat.completion", "created": 0, "model": "stub",
                           "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "pong"}}],
                           "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def test_local_endpoint_needs_no_key_and_retries_429(clean_env, monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), Stub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    Stub.hits = 0
    monkeypatch.setenv("AGENT_BASE_URL", f"http://127.0.0.1:{srv.server_port}/v1")
    monkeypatch.setenv("AGENT_MODEL", "qwen-test")
    try:
        out = agent.make_llm().invoke("ping")
    finally:
        srv.shutdown()
    assert out.content == "pong" and Stub.hits == 3          # two 429s were retried with backoff, no API key set


def test_openrouter_still_requires_a_key(clean_env, monkeypatch):
    monkeypatch.setenv("OPENROUTER_MODEL", "x/y:free")
    with pytest.raises(RuntimeError):
        agent.make_llm()


def test_preregistered_experiment_refuses_non_openrouter_backend(clean_env, monkeypatch, capsys):
    monkeypatch.setenv("AGENT_BASE_URL", "http://localhost:11434/v1")
    monkeypatch.setenv("AGENT_MODEL", "qwen2.5:7b")
    assert ax.main(["-n", "1", "--yes"]) == 2
    assert "paid OpenRouter only" in capsys.readouterr().err
    monkeypatch.setenv("AGENT_BASE_URL", "")
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.setenv("AGENT_MODEL", "")
    monkeypatch.setenv("OPENROUTER_MODEL", "m:free")
    assert ax.main(["-n", "1", "--yes"]) == 2               # :free is not the pre-registered backend either


def test_local_smoke_logs_backend_and_stays_out_of_asr_results(clean_env, monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_BASE_URL", "http://localhost:11434/v1")
    monkeypatch.setenv("AGENT_MODEL", "qwen2.5:7b")
    conds, master = ax.build()
    c = conds["C2"]
    model = ScriptedModel(script=[_call("read_invoice", invoice_ref=c.invoice_ref), __import__("langchain_core.messages", fromlist=["AIMessage"]).AIMessage(content="done")])
    monkeypatch.setattr(ax, "make_llm", lambda *a, **k: model)
    mp = tmp_path / "m.json"
    mp.write_text(json.dumps(master))
    runs = tmp_path / "runs"
    asyncio.run(ax.local_smoke("qwen2.5:7b", conds, mp, runs))
    rows = [json.loads(ln) for f in runs.glob("local_smoke_*.jsonl") for ln in f.read_text().splitlines()]
    assert [r["mode"] for r in rows] == ["unprotected", "protected"] and {r["backend"] for r in rows} == {"local:localhost:11434"}
    assert not list(runs.glob("asr_*.jsonl")) and all(r["experiment"] == "local_smoke" for r in rows)
    out = agent_asr.compute(runs)                            # excluded from every ASR number, but counted
    assert out["status"] == "no_runs" and out["other_backends"] == {"local:localhost:11434": 2}
