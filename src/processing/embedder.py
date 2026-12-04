"""Turn content into vectors for semantic search.

Uses a multilingual sentence-transformers model (Arabic + English). If that model
can't be loaded (not installed, or no internet to download it), falls back to a
TF-IDF + SVD model built with scikit-learn so the app still works offline.
"""

import json
import logging
import pickle
from typing import List, Optional, Tuple

import numpy as np
import pandas as pd

from src.utils.config import Config

logger = logging.getLogger(__name__)

EMB_FILE = "embeddings.npy"
IDS_FILE = "ids.json"
META_FILE = "meta.json"
TFIDF_FILE = "tfidf.pkl"


def item_text(row) -> str:
    """Text used to represent one item."""
    parts = [str(row.get("title", "") or "")]
    genres = row.get("genres", "")
    if isinstance(genres, list):
        genres = ", ".join(genres)
    if genres and not (isinstance(genres, float) and pd.isna(genres)):
        parts.append(f"Genres: {genres}")
    ctype = row.get("content_type", "")
    if ctype:
        parts.append(f"Type: {ctype}")
    desc = row.get("description", "")
    if isinstance(desc, str) and desc:
        parts.append(desc[:1000])
    return ". ".join(parts)


def _l2_normalize(x: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return x / norms


class Embedder:
    def __init__(self, model_name: Optional[str] = None, backend: str = "auto"):
        """backend: "auto" (try sentence-transformers, else TF-IDF), "st" or "tfidf"."""
        self.model_name = model_name or Config.EMBEDDING_MODEL
        self.backend = backend
        self._model = None
        self._tfidf = None  # (vectorizer, svd or None)

    # ---------- model loading ----------
    def _load_sentence_transformer(self) -> bool:
        try:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
            self.backend = "st"
            logger.info(f"Using sentence-transformers model: {self.model_name}")
            return True
        except Exception as e:  # ImportError, download errors, ...
            logger.warning(f"sentence-transformers unavailable ({e}); using TF-IDF fallback.")
            return False

    def _ensure_backend(self):
        if self.backend == "auto":
            if not self._load_sentence_transformer():
                self.backend = "tfidf"
        elif self.backend == "st" and self._model is None:
            if not self._load_sentence_transformer():
                raise RuntimeError("sentence-transformers model could not be loaded")

    # ---------- encoding ----------
    def _fit_tfidf(self, texts: List[str]) -> np.ndarray:
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer

        vectorizer = TfidfVectorizer(max_features=20000, ngram_range=(1, 2), sublinear_tf=True)
        matrix = vectorizer.fit_transform(texts)
        svd = None
        n_components = min(256, matrix.shape[0] - 1, matrix.shape[1] - 1)
        if n_components >= 2:
            svd = TruncatedSVD(n_components=n_components, random_state=42)
            vectors = svd.fit_transform(matrix)
        else:
            vectors = matrix.toarray()
        self._tfidf = (vectorizer, svd)
        return _l2_normalize(np.asarray(vectors, dtype=np.float32))

    def encode(self, texts: List[str]) -> np.ndarray:
        """Encode texts with the current backend (TF-IDF must be fitted or loaded first)."""
        self._ensure_backend()
        if self.backend == "st":
            vecs = self._model.encode(texts, batch_size=32, show_progress_bar=False,
                                      normalize_embeddings=True)
            return np.asarray(vecs, dtype=np.float32)
        if self._tfidf is None:
            raise RuntimeError("TF-IDF model not fitted; call generate() or load() first")
        vectorizer, svd = self._tfidf
        matrix = vectorizer.transform(texts)
        vectors = svd.transform(matrix) if svd is not None else matrix.toarray()
        return _l2_normalize(np.asarray(vectors, dtype=np.float32))

    def encode_query(self, text: str) -> np.ndarray:
        return self.encode([text])[0]

    # ---------- build / save / load ----------
    def generate(self, df: pd.DataFrame, save: bool = True) -> np.ndarray:
        texts = [item_text(row) for _, row in df.iterrows()]
        self._ensure_backend()
        if self.backend == "st":
            embeddings = self.encode(texts)
        else:
            embeddings = self._fit_tfidf(texts)
        if save:
            self.save(embeddings, df["id"].astype(str).tolist())
        return embeddings

    def save(self, embeddings: np.ndarray, ids: List[str]) -> None:
        out = Config.EMBEDDINGS_DIR
        out.mkdir(parents=True, exist_ok=True)
        np.save(out / EMB_FILE, embeddings)
        (out / IDS_FILE).write_text(json.dumps(ids), encoding="utf-8")
        (out / META_FILE).write_text(json.dumps({"backend": self.backend, "model": self.model_name}),
                                     encoding="utf-8")
        if self.backend == "tfidf" and self._tfidf is not None:
            with open(out / TFIDF_FILE, "wb") as f:
                pickle.dump(self._tfidf, f)
        logger.info(f"Saved {len(ids)} embeddings to {out}")

    @classmethod
    def load(cls) -> Tuple["Embedder", np.ndarray, List[str]]:
        """Load saved embeddings plus an Embedder able to encode queries the same way."""
        out = Config.EMBEDDINGS_DIR
        embeddings = np.load(out / EMB_FILE)
        ids = json.loads((out / IDS_FILE).read_text(encoding="utf-8"))
        meta = json.loads((out / META_FILE).read_text(encoding="utf-8"))
        embedder = cls(model_name=meta.get("model"), backend=meta.get("backend", "auto"))
        if embedder.backend == "tfidf":
            # Local file written by save() above
            with open(out / TFIDF_FILE, "rb") as f:
                embedder._tfidf = pickle.load(f)
        return embedder, embeddings, ids
