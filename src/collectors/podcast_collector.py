"""Podcasts from the iTunes Search API (no key needed)."""

import logging
from typing import List

from src.collectors.base_collector import BaseCollector

logger = logging.getLogger(__name__)

API = "https://itunes.apple.com/search"


class PodcastCollector(BaseCollector):
    def __init__(self):
        super().__init__("itunes")

    def collect(self, query: str = "movies", max_results: int = 10, country: str = "US",
                **kwargs) -> List[dict]:
        data = self._make_request(API, params={
            "term": query, "media": "podcast", "limit": min(max_results, 200), "country": country,
        })
        if not data:
            return []

        results = data.get("results", [])
        items = []
        for rank, r in enumerate(results):
            genres = [g for g in r.get("genres", []) if g != "Podcasts"]
            items.append(self._item(
                id=f"podcast_{r.get('collectionId')}",
                title=r.get("collectionName", ""),
                description=f"{r.get('artistName', '')}. {r.get('primaryGenreName', '')} podcast "
                            f"with {r.get('trackCount', 0)} episodes.",
                content_type="podcast",
                genres=genres,
                # iTunes has no popularity score: use search rank (first result = highest)
                popularity=float(len(results) - rank),
                release_date=(r.get("releaseDate") or "")[:10],
                image=r.get("artworkUrl600") or r.get("artworkUrl100", ""),
                url=r.get("collectionViewUrl", ""),
                language="",
            ))
        return items
