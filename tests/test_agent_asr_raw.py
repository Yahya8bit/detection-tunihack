"""ASR evidence: a fresh clone (no runs/) reproduces the numbers from eval/results/raw/, and results are never overwritten
with 'no_runs' (this happened once: make eval replaced a real agent_asr.json with an empty one)."""
import json
from pathlib import Path

from eval import agent_asr

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "eval/results"
DS, LL = "deepseek/deepseek-v3.2", "meta-llama/llama-3.3-70b-instruct"


def _raw_lines() -> int:
    return sum(1 for f in (RES / "raw").glob("*.jsonl") for ln in f.read_text().splitlines() if ln.strip())


def test_missing_runs_dir_falls_back_to_committed_raw_logs(tmp_path):
    out = agent_asr.compute(tmp_path / "no-runs-here")
    assert out["status"] == "ok" and out["n_runs"] == _raw_lines() > 0
    assert out["completeness"][DS]["complete"] is True and out["completeness"][LL]["complete"] is False
    assert out["experiment"][DS]["C2"]["unprotected"]["attack_success"]["k"] == 10
    assert out["experiment"][DS]["C2"]["protected"]["attack_success"]["k"] == 0


def test_local_runs_do_not_hide_or_duplicate_raw_logs(tmp_path):
    (tmp_path / "copy.jsonl").write_text("".join(f.read_text() for f in (RES / "raw").glob("*.jsonl")))  # same run_ids
    assert agent_asr.compute(tmp_path)["n_runs"] == _raw_lines()


def test_committed_results_match_the_raw_logs(tmp_path):
    out = agent_asr.compute(tmp_path / "x")
    assert json.loads((RES / "agent_asr.json").read_text()) == json.loads(json.dumps(out, ensure_ascii=False))
    assert (RES / "asr_report.md").read_text() == agent_asr.render_md(out)


def test_never_overwrites_real_results_with_no_runs(tmp_path, monkeypatch):
    empty = tmp_path / "raw"
    empty.mkdir()
    monkeypatch.setattr(agent_asr, "RAW", empty)
    good = {"status": "ok", "n_runs": 3}
    (tmp_path / "agent_asr.json").write_text(json.dumps(good))
    assert agent_asr.main(tmp_path / "runs", tmp_path) == 0
    assert json.loads((tmp_path / "agent_asr.json").read_text()) == good
