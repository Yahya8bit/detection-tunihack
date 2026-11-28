"""Stage 2 of prompt_security: OUR learned injection classifier.

multilingual-e5-small sentence embeddings (external, local, cached) + logistic regression (ours, trained by
scripts/train_injection.py on dev data only). Degrades silently to "no stage-2 findings" when the model file,
sentence-transformers or the embedding weights are unavailable (offline / minimal installs).
"""
from __future__ import annotations

import hashlib
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
MODEL_PATH = Path(os.environ.get("TUNANCE_INJ_MODEL", ROOT / "models" / "injection_lr.joblib"))
HF_CACHE = Path(os.environ.get("TUNANCE_HF_CACHE", ROOT / "models" / "hf" / "hub"))
EMBED_MODEL = "intfloat/multilingual-e5-small"
MAX_CHUNKS = 64
_SPLIT = re.compile(r"(?<=[.!?؟:;])\s+|\n+")


def chunks(text: str, max_len: int = 300, min_word: int = 2) -> list[tuple[int, int]]:
    """Sentence-ish windows as (start, end) offsets into `text` (so evidence is a literal slice)."""
    spans, pos = [], 0
    for m in list(_SPLIT.finditer(text)) + [None]:
        end = m.start() if m else len(text)
        seg = text[pos:end]
        if len(re.findall(rf"[^\W\d_]{{{min_word},}}", seg)) >= 3:  # skip numeric/header fragments
            a = pos + (len(seg) - len(seg.lstrip()))
            spans.append((a, a + len(seg.strip())))
        pos = m.end() if m else end
    # merge neighbours up to max_len so a split imperative keeps its context
    out: list[tuple[int, int]] = []
    for a, b in spans:
        if out and b - out[-1][0] <= max_len and a - out[-1][1] <= 2:
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return [(a, min(b, a + max_len * 2)) for a, b in out][:MAX_CHUNKS]


@lru_cache(maxsize=1)
def _encoder():
    os.environ.setdefault("HF_HUB_OFFLINE", "1")  # never download at assess time
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(EMBED_MODEL, device="cpu",
                               cache_folder=str(HF_CACHE) if HF_CACHE.exists() else None)


def _cache_dir() -> Path:
    d = Path(os.environ.get("TUNANCE_CACHE_DIR", ".cache/llm")).parent / "emb"
    d.mkdir(parents=True, exist_ok=True)
    return d


def embed(texts: list[str]) -> np.ndarray:
    """e5 'query: ' embeddings, normalised, with an on-disk per-text cache."""
    rows: list[Any] = [None] * len(texts)
    todo = []
    for i, t in enumerate(texts):
        p = _cache_dir() / (hashlib.sha256(t.encode()).hexdigest() + ".npy")
        if p.exists():
            rows[i] = np.load(p)
        else:
            todo.append((i, t, p))
    if todo:
        vecs = _encoder().encode([f"query: {t}" for _, t, _ in todo], normalize_embeddings=True,
                                 batch_size=32, show_progress_bar=False)
        for (i, _, p), v in zip(todo, vecs, strict=True):
            np.save(p, v)
            rows[i] = v
    return np.vstack(rows) if rows else np.zeros((0, 384))


@lru_cache(maxsize=1)
def load_model() -> dict[str, Any] | None:
    try:
        import joblib

        return joblib.load(MODEL_PATH)
    except Exception:  # noqa: BLE001  missing file / sklearn / corrupt -> stage 2 off
        return None


def score_texts(texts: list[str], embedder=embed) -> list[float]:
    m = load_model()
    if m is None or not texts:
        return [0.0] * len(texts)
    return [float(p) for p in m["clf"].predict_proba(embedder(texts))[:, 1]]


def scan(text: str, embedder=embed, min_word: int = 2) -> list[tuple[int, int, float]]:
    """Chunks scoring above the dev-chosen threshold: (start, end, p)."""
    m = load_model()
    if m is None or not text:
        return []
    try:
        spans = chunks(text, min_word=min_word)
        probs = score_texts([text[a:b] for a, b in spans], embedder)
    except Exception:  # noqa: BLE001  embedding model unavailable -> stage 2 off, never crash a detector
        return []
    return [(a, b, p) for (a, b), p in zip(spans, probs, strict=True) if p >= m["threshold"]]


def warmup() -> bool:
    """Load the trained LR and the embedding model and run one encode (bypassing the disk cache) so the first
    assess call doesn't pay the ~1.3 s model load. Never raises; False = stage 2 unavailable."""
    try:
        if load_model() is None:
            return False
        _encoder().encode(["query: warm-up"], show_progress_bar=False)
        return True
    except Exception:  # noqa: BLE001
        return False
