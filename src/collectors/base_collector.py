"""Base class shared by all data collectors."""

import logging
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import requests

from src.utils.config import Config

logger = logging.getLogger(__name__)

# Fields every collector returns for each item
ITEM_FIELDS = [
    "id", "title", "description", "content_type", "source", "genres",
    "popularity", "release_date", "image", "url", "language",
]


class BaseCollector(ABC):
    def __init__(self, source_name: str, max_retries: int = 3):
        self.source_name = source_name
        self.max_retries = max_retries
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": f"{Config.APP_NAME}/{Config.VERSION}"})

    @abstractmethod
    def collect(self, **kwargs) -> List[Dict[str, Any]]:
        """Return a list of items in the common ITEM_FIELDS format."""

    def _make_request(self, url: str, params: Optional[dict] = None,
                      headers: Optional[dict] = None) -> Optional[dict]:
        """GET a JSON endpoint with simple retries. Returns None on failure."""
        for attempt in range(1, self.max_retries + 1):
            try:
                response = requests.get(url, params=params, headers=headers,
                                        timeout=Config.REQUEST_TIMEOUT)
                response.raise_for_status()
                return response.json()
            except requests.RequestException as e:
                logger.warning(f"[{self.source_name}] GET failed ({attempt}/{self.max_retries}): {e}")
                if attempt < self.max_retries:
                    time.sleep(attempt)
        return None

    def _post_json(self, url: str, payload: dict) -> Optional[dict]:
        """POST a JSON body (used for GraphQL APIs). Returns None on failure."""
        for attempt in range(1, self.max_retries + 1):
            try:
                response = requests.post(url, json=payload, timeout=Config.REQUEST_TIMEOUT)
                response.raise_for_status()
                return response.json()
            except requests.RequestException as e:
                logger.warning(f"[{self.source_name}] POST failed ({attempt}/{self.max_retries}): {e}")
                if attempt < self.max_retries:
                    time.sleep(attempt)
        return None

    def _item(self, **fields) -> Dict[str, Any]:
        """Build an item with every common field present."""
        item = {key: fields.get(key, "") for key in ITEM_FIELDS}
        item["source"] = item["source"] or self.source_name
        # Stored as a comma-separated string so it survives CSV round-trips
        if isinstance(item["genres"], (list, tuple)):
            item["genres"] = ",".join(str(g) for g in item["genres"] if g)
        return item
