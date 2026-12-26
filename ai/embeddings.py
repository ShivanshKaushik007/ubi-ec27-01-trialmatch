"""Local free embedding wrapper using sentence-transformers (`all-MiniLM-L6-v2`).

Why lazy-load the model?
- Fast startup for health checks and unit tests that don't invoke RAG.
- Caches the loaded model in memory once per process (~100 MB RAM, 384-dim vectors).
- Normalized vectors allow cosine similarity to be computed accurately and quickly.
"""

from __future__ import annotations

import logging
import math
import os
from functools import lru_cache

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def _load_model(model_name: str):
    from sentence_transformers import SentenceTransformer

    logger.info("Loading local embedding model: %s", model_name)
    return SentenceTransformer(model_name)


def embed_texts(texts: list[str], model_name: str | None = None) -> list[list[float]]:
    """Convert a list of texts into L2-normalized 384-dim float vectors."""
    if not texts:
        return []
    name = model_name or os.getenv("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)
    model = _load_model(name)
    vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return [[float(x) for x in row] for row in vectors]


def embed_query(query: str, model_name: str | None = None) -> list[float]:
    """Embed a single user question or search string."""
    return embed_texts([query], model_name=model_name)[0]


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Pure-Python cosine similarity (used in SQLite unit tests & fallback scoring)."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return float(dot / (norm_a * norm_b))
