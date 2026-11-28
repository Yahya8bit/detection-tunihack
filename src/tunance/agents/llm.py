"""LLM client: OpenRouter via httpx, on-disk cache, strict-JSON helper, offline fallback.

All LLM use in Tunance goes through here. TUNANCE_OFFLINE=1 (or no key) -> never touches network;
returns the caller-supplied deterministic fallback.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

import httpx

URL = "https://openrouter.ai/api/v1/chat/completions"


def offline() -> bool:
    return os.environ.get("TUNANCE_OFFLINE", "0") == "1" or not os.environ.get("OPENROUTER_API_KEY")


def _cache_path(key: str) -> Path:
    d = Path(os.environ.get("TUNANCE_CACHE_DIR", ".cache/llm"))
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{key}.json"


def complete(prompt: str, *, system: str = "", fallback: str = "", model: str | None = None) -> str:
    """Return completion text; cached on SHA256(model+system+prompt). Offline -> cache hit or fallback."""
    model = model or os.environ.get("OPENROUTER_MODEL", "")
    key = hashlib.sha256(f"{model}\x00{system}\x00{prompt}".encode()).hexdigest()
    p = _cache_path(key)
    if p.exists():
        return json.loads(p.read_text())["text"]
    if offline() or not model:
        return fallback
    r = httpx.post(
        URL,
        headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
        json={"model": model, "temperature": 0,
              "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]},
        timeout=60,
    )
    r.raise_for_status()
    text = r.json()["choices"][0]["message"]["content"]
    p.write_text(json.dumps({"model": model, "text": text}))
    return text


def complete_json(prompt: str, *, system: str = "", fallback: dict[str, Any] | None = None,
                  model: str | None = None) -> dict[str, Any]:
    """Strict JSON: parse failure -> fallback (never raises on bad model output)."""
    fb = fallback if fallback is not None else {}
    raw = complete(prompt, system=system + "\nReply with a single JSON object only.",
                   fallback=json.dumps(fb), model=model)
    try:
        s = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        out = json.loads(s)
        return out if isinstance(out, dict) else fb
    except json.JSONDecodeError:
        return fb
