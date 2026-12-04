"""YouTube videos via the YouTube Data API v3. Needs YOUTUBE_API_KEY."""

import logging
from typing import List

from src.collectors.base_collector import BaseCollector
from src.utils.config import Config

logger = logging.getLogger(__name__)

API = "https://www.googleapis.com/youtube/v3"


class YouTubeCollector(BaseCollector):
    def __init__(self, api_key: str = None):
        super().__init__("youtube")
        self.api_key = api_key or Config.YOUTUBE_API_KEY

    def collect(self, query: str = "movie trailers", max_results: int = 10, **kwargs) -> List[dict]:
        if not self.api_key:
            logger.warning("YOUTUBE_API_KEY is not set; skipping YouTube.")
            return []

        search = self._make_request(f"{API}/search", params={
            "key": self.api_key, "q": query, "part": "snippet", "type": "video",
            "maxResults": min(max_results, 50),
        })
        if not search:
            return []

        ids = [it["id"]["videoId"] for it in search.get("items", []) if it.get("id", {}).get("videoId")]
        if not ids:
            return []

        # Second call for view counts, used as popularity
        stats = self._make_request(f"{API}/videos", params={
            "key": self.api_key, "id": ",".join(ids), "part": "snippet,statistics",
        }) or {}

        items = []
        for v in stats.get("items", []):
            sn = v.get("snippet", {})
            thumbs = sn.get("thumbnails", {})
            image = (thumbs.get("high") or thumbs.get("medium") or thumbs.get("default") or {}).get("url", "")
            items.append(self._item(
                id=f"youtube_{v['id']}",
                title=sn.get("title", ""),
                description=sn.get("description", ""),
                content_type="youtube",
                genres=sn.get("tags", [])[:5],
                popularity=float(v.get("statistics", {}).get("viewCount", 0)),
                release_date=sn.get("publishedAt", "")[:10],
                image=image,
                url=f"https://www.youtube.com/watch?v={v['id']}",
                language=sn.get("defaultAudioLanguage", sn.get("defaultLanguage", "")),
            ))
        return items
