"""Hybrid recommender: semantic similarity + popularity + user preferences, re-ranked with MMR."""

import logging
from typing import Dict, Iterable, List, Optional

import numpy as np
import pandas as pd

from src.processing.cleaner import DataCleaner
from src.recommender.mmr import mmr_rerank
from src.utils.config import Config

logger = logging.getLogger(__name__)


class HybridRecommender:
    def __init__(self, df: pd.DataFrame, embeddings: np.ndarray, embedder=None,
                 semantic_weight: float = Config.SEMANTIC_WEIGHT,
                 popularity_weight: float = Config.POPULARITY_WEIGHT,
                 preference_weight: float = Config.PREFERENCE_WEIGHT,
                 mmr_lambda: float = Config.MMR_LAMBDA):
        if len(df) != len(embeddings):
            raise ValueError(f"df has {len(df)} rows but there are {len(embeddings)} embeddings")
        self.df = df.reset_index(drop=True)
        emb = np.asarray(embeddings, dtype=np.float32)
        norms = np.linalg.norm(emb, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        self.embeddings = emb / norms
        self.embedder = embedder
        self.w_sem, self.w_pop, self.w_pref = semantic_weight, popularity_weight, preference_weight
        self.mmr_lambda = mmr_lambda

        if "popularity" in self.df.columns:
            pop = pd.to_numeric(self.df["popularity"], errors="coerce").fillna(0.0).to_numpy(np.float32)
        else:
            pop = np.zeros(len(self.df), dtype=np.float32)
        span = float(pop.max() - pop.min()) if len(pop) else 0.0
        self._pop = (pop - pop.min()) / span if span else np.zeros(len(self.df), dtype=np.float32)

        cleaner = DataCleaner()
        genres = self.df["genres"] if "genres" in self.df.columns else pd.Series([""] * len(self.df))
        self._genres = [set(cleaner.normalize_genres(g)) for g in genres]
        self._types = (self.df["content_type"].astype(str).str.lower().tolist()
                       if "content_type" in self.df.columns else [""] * len(self.df))
        self._id_to_pos = {str(i): p for p, i in enumerate(self.df.get("id", pd.Series(range(len(self.df)))))}

    @classmethod
    def from_saved(cls, df: pd.DataFrame) -> "HybridRecommender":
        """Build from data/embeddings, aligning rows to the saved ids."""
        from src.processing.embedder import Embedder

        embedder, embeddings, ids = Embedder.load()
        pos = {str(i): k for k, i in enumerate(ids)}
        df = df[df["id"].astype(str).isin(pos)].copy()
        df["_pos"] = df["id"].astype(str).map(pos)
        df = df.sort_values("_pos")
        return cls(df.drop(columns="_pos"), embeddings[df["_pos"].to_numpy()], embedder=embedder)

    # ---------- scoring ----------
    def _preference_scores(self, preferences: Optional[Dict]) -> np.ndarray:
        scores = np.zeros(len(self.df), dtype=np.float32)
        if not preferences:
            return scores
        types = {t.lower() for t in preferences.get("content_types", [])}
        genres = {g.lower() for g in preferences.get("genres", [])}
        for i in range(len(self.df)):
            s = 0.0
            if types and self._types[i] in types:
                s += 0.5
            if genres and self._genres[i] & genres:
                s += 0.5
            scores[i] = s
        return scores

    def _filter_mask(self, content_types: Optional[Iterable[str]], exclude_ids: Iterable[str]) -> np.ndarray:
        mask = np.ones(len(self.df), dtype=bool)
        if content_types:
            wanted = {t.lower() for t in content_types}
            mask &= np.array([t in wanted for t in self._types])
        for item_id in exclude_ids or []:
            p = self._id_to_pos.get(str(item_id))
            if p is not None:
                mask[p] = False
        return mask

    def _rank(self, query_vec: np.ndarray, top_k: int, preferences: Optional[Dict],
              content_types: Optional[Iterable[str]], exclude_ids: Iterable[str],
              diversify: bool) -> List[dict]:
        semantic = self.embeddings @ query_vec
        score = (self.w_sem * semantic + self.w_pop * self._pop
                 + self.w_pref * self._preference_scores(preferences))
        mask = self._filter_mask(content_types, exclude_ids)
        candidates = np.where(mask)[0]
        if len(candidates) == 0:
            return []

        pool = candidates[np.argsort(-score[candidates])][: max(top_k * 5, top_k)]
        if diversify and len(pool) > top_k:
            order = mmr_rerank(query_vec, self.embeddings, pool.tolist(), top_k=top_k,
                               lambda_=self.mmr_lambda, relevance=score[pool])
        else:
            order = pool[:top_k].tolist()

        results = []
        for p in order:
            item = self.df.iloc[p].to_dict()
            item["similarity"] = float(max(0.0, semantic[p]))
            item["score"] = float(score[p])
            results.append(item)
        return results

    # ---------- public API ----------
    def search(self, query: str, top_k: int = 10, preferences: Optional[Dict] = None,
               content_types: Optional[Iterable[str]] = None, diversify: bool = True) -> List[dict]:
        """Recommend items for a free-text query (Arabic or English)."""
        if not query or not query.strip():
            return []
        if self.embedder is None:
            raise RuntimeError("An embedder is needed to encode text queries")
        q = self.embedder.encode_query(query.strip())
        q = q / (np.linalg.norm(q) or 1.0)
        return self._rank(q, top_k, preferences, content_types, [], diversify)

    def recommend_similar(self, item_id: str, top_k: int = 10, preferences: Optional[Dict] = None,
                          diversify: bool = True) -> List[dict]:
        """Items similar to one item (the item itself is excluded)."""
        p = self._id_to_pos.get(str(item_id))
        if p is None:
            return []
        return self._rank(self.embeddings[p], top_k, preferences, None, [item_id], diversify)

    def recommend_for_user(self, liked_ids: Iterable[str], top_k: int = 10,
                           preferences: Optional[Dict] = None) -> List[dict]:
        """Recommend from the average vector of items the user liked."""
        positions = [self._id_to_pos[str(i)] for i in liked_ids if str(i) in self._id_to_pos]
        if not positions:
            return self.popular(top_k, preferences)
        profile = self.embeddings[positions].mean(axis=0)
        profile = profile / (np.linalg.norm(profile) or 1.0)
        return self._rank(profile, top_k, preferences, None, liked_ids, True)

    def popular(self, top_k: int = 10, preferences: Optional[Dict] = None) -> List[dict]:
        score = self._pop + self.w_pref * self._preference_scores(preferences)
        order = np.argsort(-score)[:top_k]
        return [dict(self.df.iloc[p].to_dict(), similarity=0.0, score=float(score[p])) for p in order]
