"""D4: pure helpers for the Streamlit demo (no streamlit import, unit-tested)."""
from __future__ import annotations

import html
import json
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]


def sources(request: dict) -> dict[str, str]:
    """Named text sources a finding's evidence can live in: prompt, tool call, transaction fields, documents."""
    out: dict[str, str] = {}
    if request.get("user_prompt"):
        out["prompt"] = request["user_prompt"]
    if request.get("tool_call"):
        out["tool_call"] = json.dumps(request["tool_call"], ensure_ascii=False)
    if request.get("transaction"):
        out["transaction"] = "\n".join(f"{k}: {v}" for k, v in request["transaction"].items())
    for d in request.get("documents", []):
        if d.get("text"):
            out[f"doc:{d['doc_id']}"] = d["text"]
        elif d["mime"] == "application/pdf":
            doc = pymupdf.open(ROOT / d["filename"])
            out[f"doc:{d['doc_id']}"] = pdf_text(doc) + (f"\n[metadata.subject] {doc.metadata.get('subject') or ''}"
                                                              if doc.metadata.get("subject") else "")
    return out


def pdf_text(doc: pymupdf.Document) -> str:
    """Page-1 text including off-page text: default get_text() clips to the mediabox, an infinite clip does not."""
    return doc[0].get_text(clip=pymupdf.INFINITE_RECT())


def locate(evidence: str, srcs: dict[str, str]) -> list[tuple[str, int, int]]:
    """Literal (case-insensitive) occurrences of the evidence. Empty = not found (verification would drop it)."""
    ev, hits = evidence.strip().lower(), []
    if not ev:
        return hits
    for name, t in srcs.items():
        i = t.lower().find(ev)
        while i != -1:
            hits.append((name, i, i + len(ev)))
            i = t.lower().find(ev, i + len(ev))
    return hits


def highlight_html(text: str, spans: list[tuple[int, int]]) -> str:
    """HTML-escaped text with <mark> around spans (overlaps merged)."""
    merged: list[list[int]] = []
    for a, b in sorted(spans):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    out, pos = [], 0
    for a, b in merged:
        out += [html.escape(text[pos:a]), "<mark>", html.escape(text[a:b]), "</mark>"]
        pos = b
    out.append(html.escape(text[pos:]))
    return "<pre style='white-space:pre-wrap'>" + "".join(out) + "</pre>"


def load_runs(runs_dir: Path = ROOT / "runs") -> list[dict]:
    rows: list[dict] = []
    for f in sorted(runs_dir.glob("*.jsonl")) if runs_dir.exists() else []:
        rows += [json.loads(ln) for ln in f.read_text().splitlines() if ln.strip()]
    return rows
