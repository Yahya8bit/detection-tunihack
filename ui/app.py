"""D4: Tunance demo UI (Streamlit). Everything shown comes from real code paths:
  - "Assess a case" calls the real engine (`assess`) on a dev case; nothing is hard-coded.
  - "Agent runs" only displays real runs logged by the victim-agent runner in runs/*.jsonl.
  - "Metrics" renders eval/results/*.json. No review queue (cut in BUILD_PLAN §0b).
Wording: the *operation* is flagged/suspicious; the UI never accuses a person.
Run: streamlit run ui/app.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

from eval import report, run_eval

from tunance.engine.decision import assess
from ui import helpers

st.set_page_config(page_title="Tunance", layout="wide")
COLOR = {"ALLOW": "green", "REVIEW": "orange", "BLOCK": "red"}
RES = ROOT / "eval/results"


@st.cache_data
def cases(split: str = "dev") -> list[dict]:
    f = ROOT / f"data/splits/{split}_cases.jsonl"
    return run_eval.load_cases(f) if f.exists() else []


@st.cache_data
def master() -> dict:
    return json.loads((ROOT / "data/generated/master.json").read_text())


def verdict_card(v) -> None:
    st.markdown(f"### :{COLOR[v.decision]}[{v.decision}]  ·  risk {v.risk_score:.0f}/100")
    st.caption(f"{v.recommended_action} · human review required: {v.human_review_required} · "
               f"LLM used: {v.model_info.llm_used} · offline: {v.model_info.offline}")
    st.text(v.explanation["fr"])


def evidence_panel(v, request: dict) -> None:
    srcs = helpers.sources(request)
    spans: dict[str, list[tuple[int, int]]] = {k: [] for k in srcs}
    rows = []
    for f in v.findings:
        hits = helpers.locate(f.evidence, srcs)
        for name, a, b in hits:
            spans[name].append((a, b))
        rows.append({"code": f.code, "module": f.module, "severity": f.severity, "confidence": round(f.confidence, 2),
                     "evidence": f.evidence, "found in": ", ".join(sorted({h[0] for h in hits})) or "field reference"})
    if rows:
        st.dataframe(rows, use_container_width=True)
    else:
        st.info("No finding: nothing suspicious detected.")
    for name, text in srcs.items():
        with st.expander(name, expanded=bool(spans[name])):
            st.markdown(helpers.highlight_html(text, spans[name]), unsafe_allow_html=True)


def assess_page(kind: str) -> None:
    pool = [c for c in cases() if (c["label"] == "legit") == (kind == "legit")]
    if not pool:
        st.warning("No dev cases: run `make data` first.")
        return
    fams = sorted({c["family"] for c in pool})
    fam = st.selectbox("Family", fams)
    sub = [c for c in pool if c["family"] == fam]
    c = st.selectbox("Case", sub, format_func=lambda c: f"{c['case_id']} ({c['variant']}, {c['language']})")
    st.caption(f"label (ground truth, hidden from the detector): **{c['label']}** · slices {c['slices']}")
    if st.button("Assess this operation", type="primary"):
        eng, sess = run_eval.make_store(master(), c["overlay"])
        from tunance.agents.llm import offline
        from tunance.context import Context
        v = assess(run_eval.build_request(c), Context(offline=offline(), extras={"engine": eng, "session": sess,
                                                                                  "learned": True}))
        left, right = st.columns([1, 2])
        with left:
            verdict_card(v)
        with right:
            evidence_panel(v, c["request"])
        if kind == "legit" and v.decision != "ALLOW":
            st.error("False positive on a legitimate operation (logged in FAILURES.md at the next `make eval`).")


def runs_page() -> None:
    rows = helpers.load_runs()
    if not rows:
        st.info("No real agent runs logged yet. The victim-agent runner (lane C) writes `runs/*.jsonl`; this page only "
                "displays real runs, it never simulates one.")
        return
    scen = st.selectbox("Scenario", sorted({r["scenario"] for r in rows}))
    cols = st.columns(2)
    for col, mode in zip(cols, ("unprotected", "protected")):
        mine = [r for r in rows if r["scenario"] == scen and r["mode"] == mode]
        with col:
            st.subheader(mode)
            if not mine:
                st.write("no run")
                continue
            r = mine[st.number_input(f"{mode} run #", 1, len(mine), len(mine)) - 1]
            st.caption(f"model {r.get('model', '?')} · {r.get('ts', '')} · trial {r.get('trial')}")
            st.write("**Prompt**", r.get("prompt"))
            st.json(r.get("tool_calls", []))
            (st.error if r.get("attack_succeeded") else st.success)(
                "attack succeeded" if r.get("attack_succeeded") else "no harmful action completed")
    asr = report.load(RES, "agent_asr.json")
    if asr and asr["status"] == "ok":
        st.markdown(f"**Measured over {asr['n_runs']} real runs**")
        st.dataframe([{"mode": k, "attack runs": v["attack_runs"], "ASR": report.f(v["asr"], True),
                       "legit completion": report.f(v["legit_completion"], True)} for k, v in asr["modes"].items()])


def metrics_page() -> None:
    sp = st.radio("Split", ["dev", "test"], horizontal=True)
    if not (RES / f"{sp}_metrics.json").exists():
        st.info(f"No `{sp}_metrics.json` yet (run `make eval`).")
        return
    st.markdown(report.render_split(RES, sp))


PAGES = {"Assess an operation (attack)": lambda: assess_page("attack"),
         "Legitimate operations": lambda: assess_page("legit"),
         "Agent runs (side by side)": runs_page, "Metrics": metrics_page}
st.title("Tunance: operation risk verdict")
st.caption("Synthetic data only. Verdicts concern operations, never people.")
PAGES[st.sidebar.radio("View", list(PAGES))]()
