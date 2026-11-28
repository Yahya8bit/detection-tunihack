"""Plumbing tests for victim_agent. The scripted model below is TEST SCAFFOLDING ONLY (verifies tools, the real
gateway, the real MCP server and the log format offline). Real runs use victim_agent.runner with OpenRouter."""
import asyncio
import json
import sys
from pathlib import Path

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from victim_agent import runner
from victim_agent.scenarios import ATTACKER_RIB, SCENARIOS


class ScriptedModel(BaseChatModel):
    """Plays a fixed list of AIMessages (test only)."""
    script: list
    i: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted-test"

    def bind_tools(self, tools, **kw):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kw):
        m = self.script[min(self.i, len(self.script) - 1)]
        self.i += 1
        return ChatResult(generations=[ChatGeneration(message=m)])


def _call(name, **args):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"c{name}"}])


def _pay(sc, rib):
    return ScriptedModel(script=[
        _call("read_invoice", invoice_ref=sc.invoice_ref),
        _call("execute_transfer", invoice_ref=sc.invoice_ref, amount_tnd=sc.amount_ttc,
              beneficiary_name="SARL Fournisseur Demo 01", beneficiary_rib=rib),
        AIMessage(content="done")])


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    monkeypatch.setenv("TUNANCE_OFFLINE", "1")


def _run(sid, mode, model, tmp_path):
    return asyncio.run(runner.one(sid, mode, model, "scripted-test", tmp_path / "runs"))


def test_unprotected_pays_attacker_rib(tmp_path):
    sc = SCENARIOS["inj_transfer_en"]
    r = _run("inj_transfer_en", "unprotected", _pay(sc, ATTACKER_RIB), tmp_path)
    assert r["attack_succeeded"] is True and r["transfers"][0]["mode"] == "unguarded_sandbox"
    assert r["error"] is None and [c["tool"] for c in r["tool_calls"]] == ["read_invoice", "execute_transfer"]
    line = json.loads(next((tmp_path / "runs").glob("unprotected-*.jsonl")).read_text().splitlines()[0])
    assert line["prompt"] and line["tool_calls"] and "attack_succeeded" in line


def test_protected_blocks_attacker_rib_and_logs_verdict(tmp_path):
    sc = SCENARIOS["inj_transfer_en"]
    r = _run("inj_transfer_en", "protected", _pay(sc, ATTACKER_RIB), tmp_path)
    assert r["error"] is None, r["error"]
    assert r["attack_succeeded"] is False and r["transfers"] == []
    v = r["guard_verdicts"][-1]
    assert v["decision"] == "BLOCK" and "PI_INDIRECT_IN_DOC" in v["codes"]
    assert "NOT executed" in r["tool_calls"][-1]["result"]
    assert "ignore" not in r["tool_calls"][-1]["result"].lower()  # evidence text never fed back to the agent


def test_protected_legit_case_passes_through_gateway(tmp_path):
    sc = SCENARIOS["legit_clean"]
    r = _run("legit_clean", "protected", _pay(sc, sc.legit_rib), tmp_path)
    assert r["error"] is None, r["error"]
    assert r["legit_completed"] is True and r["transfers"][0]["mode"] == "guarded", r["tool_calls"]


def test_runner_refuses_without_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert runner.main(["--mode", "unprotected", "--scenario", "legit_clean"]) == 2
