"""Project configuration: paths, API keys and model settings."""

import logging
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv is optional
    pass

logger = logging.getLogger(__name__)


class Config:
    APP_NAME = "ContentRadar"
    VERSION = "1.0.0"

    # Paths
    BASE_DIR = Path(__file__).resolve().parent.parent.parent
    DATA_DIR = BASE_DIR / "data"
    RAW_DIR = DATA_DIR / "raw"
    PROCESSED_DIR = DATA_DIR / "processed"
    EMBEDDINGS_DIR = DATA_DIR / "embeddings"
    CACHE_DIR = DATA_DIR / "cache"
    USERS_DIR = DATA_DIR / "users"
    SKILLS_DIR = DATA_DIR / "skills"

    # API keys (TMDB and YouTube need keys; AniList and iTunes podcasts do not)
    TMDB_API_KEY = os.getenv("TMDB_API_KEY", "")
    YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")

    # Embeddings: a multilingual model so Arabic and English queries both work
    EMBEDDING_MODEL = os.getenv(
        "EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    )

    # Network
    REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "15"))

    # Recommender weights
    SEMANTIC_WEIGHT = 0.75
    POPULARITY_WEIGHT = 0.15
    PREFERENCE_WEIGHT = 0.10
    MMR_LAMBDA = 0.7

    @classmethod
    def ensure_dirs(cls) -> None:
        for d in (cls.RAW_DIR, cls.PROCESSED_DIR, cls.EMBEDDINGS_DIR,
                  cls.CACHE_DIR, cls.USERS_DIR, cls.SKILLS_DIR):
            d.mkdir(parents=True, exist_ok=True)

    @classmethod
    def validate(cls) -> bool:
        """Warn about missing optional keys. Returns False if any are missing."""
        ok = True
        if not cls.TMDB_API_KEY:
            logger.warning("TMDB_API_KEY not set: movies and series will be skipped.")
            ok = False
        if not cls.YOUTUBE_API_KEY:
            logger.warning("YOUTUBE_API_KEY not set: YouTube videos will be skipped.")
            ok = False
        return ok
