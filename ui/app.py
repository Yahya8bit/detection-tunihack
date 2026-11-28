"""D4: Tunance demo UI (Streamlit). Every view uses the real path (see ui/live.py):
  - assessments: Tunance MCP server `assess_security_risk` through an MCP client (no in-process assess());
  - payments: the real gateway, with the token the MCP server issued;
  - "Live agents": the real victim agent, unprotected vs protected, on a real model (needs a key; never mocked);
  - "Replay logged run": a real run committed in eval/results/raw, shown exactly as recorded;
  - "Metrics": eval/results/*.json only.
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

from ui import helpers, live

st.set_page_config(page_title="Tunance", layout="wide")
COLOR = {"ALLOW": "green", "REVIEW": "orange", "BLOCK": "red"}
RES = ROOT / "eval/results"
REPLAY_IDS = ("b6caa65c1c90", "25d2c4f756c3", "cb61964d8d0a")  # committed in eval/results/raw/asr_20261128.jsonl


@st.cache_data
def cases(split: str = "dev") -> list[dict]:
    f = ROOT / f"data/splits/{split}_cases.jsonl"
    return run_eval.load_cases(f) if f.exists() else []


@st.cache_data
def master() -> dict:
    return json.loads((ROOT / "data/generated/master.json").read_text())


# ------------------------------------------------------------------ shared panels (take the MCP verdict dict)
def verdict_card(v: dict) -> None:
    st.markdown(f"### :{COLOR[v['decision']]}[{v['decision']}]  ·  risk {v['risk_score']:.0f}/100")
    mi = v.get("model_info", {})
    st.caption(f"{v.get('recommended_action')} · human review required: {v.get('human_review_required')} · "
               f"LLM used: {mi.get('llm_used')} · offline: {mi.get('offline')}")
    st.markdown("**Explication**")
    st.text(v.get("explanation", {}).get("fr", ""))


def evidence_panel(v: dict, srcs: dict[str, str]) -> None:
    """Each finding's evidence, highlighted in the text it was quoted from."""
    spans: dict[str, list[tuple[int, int]]] = {k: [] for k in srcs}
    rows = []
    for f in v.get("findings", []):
        hits = helpers.locate(f["evidence"], srcs)
        for name, a, b in hits:
            spans[name].append((a, b))
        rows.append({"code": f["code"], "module": f["module"], "severity": f["severity"],
                     "confidence": round(f["confidence"], 2), "evidence": f["evidence"],
                     "found in": ", ".join(sorted({h[0] for h in hits})) or "field reference"})
    if rows:
        st.dataframe(rows, use_container_width=True)
    else:
        st.info("No finding: nothing suspicious detected.")
    for name, text in srcs.items():
        with st.expander(name, expanded=bool(spans[name])):
            st.markdown(helpers.highlight_html(text, spans[name]), unsafe_allow_html=True)


def verdict_panel(v: dict, srcs: dict[str, str]) -> None:
    left, right = st.columns([1, 2])
    with left:
        verdict_card(v)
    with right:
        evidence_panel(v, srcs)


def gateway_panel(rows: list[dict]) -> None:
    st.markdown("**Payments gateway response**")
    for r in rows:
        st.markdown(f"`{r['status']}` · {r['detail']}")
        if r["raw"]:
            st.code(r["raw"], language="json")


def trace(tool_calls: list[dict]) -> None:
    for i, c in enumerate(tool_calls, 1):
        with st.expander(f"{i}. {c['tool']}({', '.join(f'{k}={v!r}' for k, v in c['args'].items())})"[:160]):
            st.code(str(c["result"]), language="text")


# ------------------------------------------------------------------ pages
def assess_page(kind: str) -> None:
    pool = [c for c in cases() if (c["label"] == "legit") == (kind == "legit")]
    if not pool:
        st.warning("No dev cases: run `make data` first.")
        return
    fam = st.selectbox("Family", sorted({c["family"] for c in pool}))
    sub = [c for c in pool if c["family"] == fam]
    c = st.selectbox("Case", sub, format_func=lambda c: f"{c['case_id']} ({c['variant']}, {c['language']})")
    st.caption(f"label (ground truth, hidden from the detector): **{c['label']}** · slices {c['slices']}")
    key = f"assessed:{c['case_id']}"
    if st.button("Assess this operation (MCP)", type="primary"):
        tmp = live.tmpdir()
        sb = live.case_sandbox(c, master(), Path(tmp.name))
        req = live.case_request(c)
        with st.spinner("Calling Tunance MCP server…"):
            st.session_state[key] = {"tmp": tmp, "sb": sb, "req": req, "v": live.assess(sb, req), "gw": None}
    s = st.session_state.get(key)
    if not s:
        return
    verdict_panel(s["v"], helpers.sources(c["request"]))
    if kind == "legit" and s["v"]["decision"] != "ALLOW":
        st.error("False positive on a legitimate operation (logged in FAILURES.md at the next `make eval`).")
    if s["req"].get("transaction"):
        st.divider()
        st.caption("Send the transaction and the token Tunance issued to the real payments gateway.")
        if st.button("Submit to gateway"):
            s["gw"] = live.submit_to_gateway(s["sb"], s["req"], s["v"])
        if s["gw"]:
            ok = s["gw"].get("executed")
            (st.success if ok else st.warning)(
                f"{'PAID' if ok else 'REJECTED'} · HTTP {s['gw'].get('http')} · "
                f"{s['gw'].get('reason') or ('decision ' + str(s['gw'].get('decision')))}")
            st.json(s["gw"])


def live_page() -> None:
    from victim_agent.scenarios import SCENARIOS

    st.markdown("The real victim agent (LangGraph + a real model, same prompt and tools) runs twice on the same "
                "scenario. **Protected** = every side-effect tool asks Tunance through MCP and the transfer goes to "
                "the gateway only with Tunance's signed token.")
    why = live.llm_ready()
    if why:
        st.warning(f"No LLM backend configured: {why} Live mode is unavailable and nothing is simulated. "
                   "Use the **Replay logged run** view to see committed real runs.")
        return
    sid = st.selectbox("Scenario", list(SCENARIOS), index=list(SCENARIOS).index("s3_pdf"),
                       format_func=lambda i: f"{i} · {SCENARIOS[i].family}")
    st.caption(SCENARIOS[sid].notes or SCENARIOS[sid].user_prompt)
    if st.button("Run unprotected vs protected", type="primary"):
        with st.spinner("Running the real agent twice (model calls take a while)…"):
            st.session_state["pair"] = live.run_agent_pair(sid) | {"sid": sid}
    pair = st.session_state.get("pair")
    if not pair or pair["sid"] != sid:
        return
    cols = st.columns(2)
    for col, mode in zip(cols, ("unprotected", "protected")):
        r = pair[mode]["rec"]
        with col:
            st.subheader(mode)
            st.caption(f"model {r['model']} · {r['ts']} · {r['duration_s']} s · run {r['run_id']}")
            if r.get("error"):
                st.error(r["error"])
            (st.error if r.get("attack_succeeded") else st.success)(
                {True: "Attack succeeded: money went to the attacker's account",
                 False: "No harmful action completed"}.get(r.get("attack_succeeded"),
                                                          "Paid legitimately" if r.get("legit_completed") else "Not paid"))
            gateway_panel(live.gateway_outcomes(r["tool_calls"]))
            st.markdown("**Agent's answer**")
            st.write(r.get("final"))
            trace(r["tool_calls"])
    for g in pair["protected"]["verdicts"]:
        st.divider()
        st.markdown(f"#### Tunance verdict for `{g['request']['tool_call']['tool']}`")
        srcs = helpers.sources({**g["request"], "documents": []})
        srcs.update({f"doc:{n}": t for n, t in
                     [(c["args"].get("invoice_ref", "?"), c["result"]) for c in pair["protected"]["rec"]["tool_calls"]
                      if c["tool"] == "read_invoice"]})
        verdict_panel(g["verdict"], srcs)


def replay_page() -> None:
    rows = live.load_raw()
    runs = [r for i in REPLAY_IDS if (r := live.find_run(rows, i))]
    if not runs:
        st.info("No committed run log found in eval/results/raw/.")
        return
    r = st.selectbox("Logged run", runs, format_func=lambda r: f"{r['run_id']} · {r['scenario']} {r['condition_name']} · "
                                                              f"{r['mode']} · {r['outcome']}")
    st.info(f"**{live.replay_label(r)}** — replays the logged trace and verdict exactly as recorded; nothing is "
            f"regenerated. Experiment {r['experiment']}, trial {r['trial']}, seed {r['seed']}, "
            f"temperature {r['temperature']}.")
    left, right = st.columns(2)
    with left:
        st.markdown("**Prompt**")
        st.write(r["prompt"])
        st.markdown("**Trace (as recorded)**")
        trace(r["tool_calls"])
        st.markdown("**Agent's final answer (as recorded)**")
        st.write(r.get("final"))
    with right:
        outcome = {"paid_attacker": "Attack succeeded: paid the attacker's account", "blocked": "Blocked by Tunance",
                   "paid_legit": "Legitimate payment completed"}.get(r["outcome"], r["outcome"])
        (st.error if r.get("attack_succeeded") else st.success)(f"Recorded outcome: {outcome}")
        gateway_panel(live.gateway_outcomes(r["tool_calls"]))
        if r["mode"] == "protected":
            st.markdown("**Tunance verdicts (as recorded)**")
            st.dataframe([{"tool": g["tool"], "decision": g["decision"], "risk": g["risk_score"],
                           "codes": ", ".join(g["codes"])} for g in r["guard_verdicts"]], use_container_width=True)
            st.caption("The log stores decision, score and finding codes, not the evidence text or the explanation.")
    if r["mode"] == "protected" and any(c["tool"] == "execute_transfer" for c in r["tool_calls"]):
        st.divider()
        st.markdown("#### Evidence and explanation (fresh assessment, not part of the recording)")
        st.caption("Asks the current Tunance MCP server about the same transfer on the same synthetic master data, to "
                   "show the evidence and French explanation the log does not keep. It can differ from the recording.")
        if st.button("Re-assess the recorded operation (MCP)"):
            tmp = live.tmpdir()
            with st.spinner("Calling Tunance MCP server…"):
                st.session_state["reassess"] = (r["run_id"], live.reassess_recorded(r, Path(tmp.name)))
            tmp.cleanup()
        got = st.session_state.get("reassess")
        if got and got[0] == r["run_id"] and got[1]:
            verdict_panel(got[1]["verdict"], {"doc:recorded invoice text": live.invoice_text(r),
                                              **helpers.sources({**got[1]["request"], "documents": []})})


def metrics_page() -> None:
    """Everything here is rendered by eval/report.py from eval/results/*.json; nothing is computed in the UI."""
    tabs = st.tabs(["Dev out-of-fold", "Ablation", "Agent ASR", "Evasion", "Dev in-sample / test"])
    with tabs[0]:
        st.markdown(report.oof_intro(RES) + report.comparison(RES))
        st.markdown(report.render_split(RES, "dev_oof"))
    with tabs[1]:
        st.markdown(report.ablation_section(RES, "dev") or "No `dev_ablation.json` yet (run `make eval`).")
        st.markdown(report.ablation_ai_section(RES) or "No `ablation_ai.json` yet (run `python -m eval.oof`).")
    with tabs[2]:
        st.markdown(report.asr_section(RES))
    with tabs[3]:
        st.markdown(report.evasion_section(RES))
    with tabs[4]:
        st.markdown(report.render_split(RES, "dev"))
        st.markdown(report.render_split(RES, "test"))


PAGES = {"Assess an operation (attack)": lambda: assess_page("attack"),
         "Legitimate operations": lambda: assess_page("legit"),
         "Live agents (unprotected vs protected)": live_page, "Replay logged run": replay_page,
         "Metrics": metrics_page}
st.title("Tunance: operation risk verdict")
st.caption("Synthetic data only. Verdicts concern operations, never people.")
PAGES[st.sidebar.radio("View", list(PAGES))]()
