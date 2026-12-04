"""Maximal Marginal Relevance (MMR) re-ranking for diverse results."""

from typing import List, Optional, Sequence

import numpy as np


def _normalize(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        n = np.linalg.norm(x)
        return x / n if n else x
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return x / norms


def mmr_rerank(query_vec: np.ndarray, doc_vecs: np.ndarray, base_indices: Sequence[int],
               top_k: int = 10, lambda_: float = 0.7,
               relevance: Optional[Sequence[float]] = None) -> List[int]:
    """Pick top_k items from base_indices balancing relevance and diversity.

    score = lambda * relevance - (1 - lambda) * max similarity to already chosen items.
    `relevance` (same order as base_indices) overrides cosine similarity to the query,
    which lets the caller rank by a hybrid score.
    """
    base_indices = list(base_indices)
    if not base_indices or top_k <= 0:
        return []

    docs = _normalize(doc_vecs)
    q = _normalize(query_vec)
    cand = docs[base_indices]
    rel = np.asarray(relevance, dtype=np.float32) if relevance is not None else cand @ q

    selected: List[int] = []
    remaining = list(range(len(base_indices)))
    while remaining and len(selected) < top_k:
        if not selected:
            best = max(remaining, key=lambda i: rel[i])
        else:
            chosen = cand[selected]
            def score(i):
                diversity = float(np.max(chosen @ cand[i]))
                return lambda_ * rel[i] - (1 - lambda_) * diversity
            best = max(remaining, key=score)
        selected.append(best)
        remaining.remove(best)

    return [base_indices[i] for i in selected]
