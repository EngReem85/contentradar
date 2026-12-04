"""Anime from the AniList GraphQL API (no key needed)."""

import logging
from typing import List

from src.collectors.base_collector import BaseCollector

logger = logging.getLogger(__name__)

API = "https://graphql.anilist.co"

QUERY = """
query ($page: Int, $perPage: Int, $search: String, $sort: [MediaSort]) {
  Page(page: $page, perPage: $perPage) {
    media(type: ANIME, search: $search, sort: $sort, isAdult: false) {
      id
      title { romaji english }
      description(asHtml: false)
      genres
      popularity
      averageScore
      startDate { year month day }
      coverImage { large }
      siteUrl
    }
  }
}
"""


class AniListCollector(BaseCollector):
    def __init__(self):
        super().__init__("anilist")

    def collect(self, query: str = None, per_page: int = 10, page: int = 1, **kwargs) -> List[dict]:
        """With no query (or "anime") returns trending anime; otherwise searches by title."""
        variables = {"page": page, "perPage": min(per_page, 50)}
        if query and query.lower() != "anime":
            variables["search"] = query
            variables["sort"] = ["SEARCH_MATCH"]
        else:
            variables["sort"] = ["TRENDING_DESC"]

        data = self._post_json(API, {"query": QUERY, "variables": variables})
        media = ((data or {}).get("data") or {}).get("Page", {}).get("media", [])

        items = []
        for m in media:
            title = m.get("title") or {}
            d = m.get("startDate") or {}
            date = ""
            if d.get("year"):
                date = str(d["year"])
                if d.get("month"):
                    date += f"-{d['month']:02d}"
                    if d.get("day"):
                        date += f"-{d['day']:02d}"
            items.append(self._item(
                id=f"anilist_{m['id']}",
                title=title.get("english") or title.get("romaji", ""),
                description=m.get("description") or "",
                content_type="anime",
                genres=m.get("genres", []),
                popularity=float(m.get("popularity") or 0),
                release_date=date,
                image=(m.get("coverImage") or {}).get("large", ""),
                url=m.get("siteUrl", ""),
                language="ja",
            ))
        return items
