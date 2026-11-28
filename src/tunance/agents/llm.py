"""LLM client: OpenRouter or a local OpenAI-compatible endpoint (Ollama) via httpx, on-disk cache, strict-JSON helper, offline fallback.

All LLM use in Tunance goes through here. TUNANCE_OFFLINE=1 (or no usable backend) -> never touches network;
returns the caller-supplied deterministic fallback.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

import httpx

OPENROUTER_URL = "https://openrouter.ai/api/v1"
URL = OPENROUTER_URL + "/chat/completions"  # kept for importers; the live URL comes from base_url()
LOCAL_HOSTS = ("localhost", "127.0.0.1", "[::1]", "host.docker.internal")


def base_url() -> str:
    """Backend selection shared with the victim agent: AGENT_BASE_URL > OPENROUTER_BASE_URL > OpenRouter."""
    return os.environ.get("AGENT_BASE_URL") or os.environ.get("OPENROUTER_BASE_URL") or OPENROUTER_URL


def agent_model(model: str | None = None) -> str | None:
    return model or os.environ.get("AGENT_MODEL") or os.environ.get("OPENROUTER_MODEL")


def backend_name(model: str | None = None, url: str | None = None) -> str:
    """openrouter | openrouter:free | local:<host:port> | openai-compatible:<host:port> (written into run records)."""
    from urllib.parse import urlparse

    url, model = url or base_url(), agent_model(model) or ""
    u = urlparse(url)
    if u.hostname and u.hostname.endswith("openrouter.ai"):
        return "openrouter:free" if model.endswith(":free") else "openrouter"
    hp = f"{u.hostname}:{u.port}" if u.port else str(u.hostname)
    return f"local:{hp}" if u.hostname in LOCAL_HOSTS or (u.hostname or "").startswith("127.") else f"openai-compatible:{hp}"


def _api_key() -> str | None:
    return os.environ.get("AGENT_API_KEY") or os.environ.get("OPENROUTER_API_KEY")


def offline() -> bool:
    """No network/LLM use: TUNANCE_OFFLINE=1, or no usable backend (OpenRouter without a key). A local /
    OpenAI-compatible endpoint (AGENT_BASE_URL, e.g. Ollama) needs no key and enables the LLM stages."""
    if os.environ.get("TUNANCE_OFFLINE", "0") == "1":
        return True
    return not _api_key() and backend_name().startswith("openrouter")


def _cache_path(key: str) -> Path:
    d = Path(os.environ.get("TUNANCE_CACHE_DIR", ".cache/llm"))
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{key}.json"


def complete(prompt: str, *, system: str = "", fallback: str = "", model: str | None = None) -> str:
    """Return completion text; cached on SHA256(model+system+prompt). Offline -> cache hit or fallback."""
    model = agent_model(model) or ""
    url = base_url().rstrip("/")
    # cache key unchanged for OpenRouter (existing caches stay valid); other backends are keyed by endpoint too
    scope = "" if url == OPENROUTER_URL else f"{url}\x00"
    key = hashlib.sha256(f"{scope}{model}\x00{system}\x00{prompt}".encode()).hexdigest()
    p = _cache_path(key)
    if p.exists():
        return json.loads(p.read_text())["text"]
    if offline() or not model:
        return fallback
    headers = {"Authorization": f"Bearer {_api_key()}"} if _api_key() else {}
    body = {"model": model, "temperature": 0,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
    for attempt in range(int(os.environ.get("AGENT_MAX_RETRIES", "4")) + 1):  # backoff on 429 / 5xx
        r = httpx.post(f"{url}/chat/completions", headers=headers, json=body, timeout=float(os.environ.get("AGENT_TIMEOUT_S", "60")))
        if r.status_code not in (429, 502, 503, 504) or attempt == int(os.environ.get("AGENT_MAX_RETRIES", "4")):
            break
        time.sleep(min(float(r.headers.get("retry-after", 2 ** attempt)), 30))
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
