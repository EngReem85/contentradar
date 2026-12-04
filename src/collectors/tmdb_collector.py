"""Movies and TV series from The Movie Database (TMDB). Needs TMDB_API_KEY."""

import logging
from typing import Dict, List

from src.collectors.base_collector import BaseCollector
from src.utils.config import Config

logger = logging.getLogger(__name__)

API = "https://api.themoviedb.org/3"
IMAGE_BASE = "https://image.tmdb.org/t/p/w500"


class TMDBCollector(BaseCollector):
    def __init__(self, api_key: str = None):
        super().__init__("tmdb")
        self.api_key = api_key or Config.TMDB_API_KEY
        self._genres: Dict[str, Dict[int, str]] = {}

    def _genre_map(self, kind: str) -> Dict[int, str]:
        if kind not in self._genres:
            data = self._make_request(f"{API}/genre/{kind}/list",
                                      params={"api_key": self.api_key, "language": "en-US"})
            self._genres[kind] = {g["id"]: g["name"] for g in (data or {}).get("genres", [])}
        return self._genres[kind]

    def collect(self, content_type: str = "movie", pages: int = 1, **kwargs) -> List[dict]:
        """content_type is "movie" or "tv". Returns popular titles."""
        if not self.api_key:
            logger.warning("TMDB_API_KEY is not set; skipping TMDB.")
            return []

        kind = "tv" if content_type in ("tv", "series") else "movie"
        genres = self._genre_map(kind)
        items = []
        for page in range(1, pages + 1):
            data = self._make_request(f"{API}/{kind}/popular",
                                      params={"api_key": self.api_key, "page": page,
                                              "language": "en-US"})
            if not data:
                break
            for r in data.get("results", []):
                poster = r.get("poster_path")
                items.append(self._item(
                    id=f"tmdb_{kind}_{r['id']}",
                    title=r.get("title") or r.get("name", ""),
                    description=r.get("overview", ""),
                    content_type="movie" if kind == "movie" else "series",
                    genres=[genres.get(g, "") for g in r.get("genre_ids", [])],
                    popularity=r.get("popularity", 0),
                    release_date=r.get("release_date") or r.get("first_air_date", ""),
                    image=f"{IMAGE_BASE}{poster}" if poster else "",
                    url=f"https://www.themoviedb.org/{kind}/{r['id']}",
                    language=r.get("original_language", ""),
                ))
        return items
