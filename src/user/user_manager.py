"""Per-user ratings, watchlist, progress and preferences stored as JSON files."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from src.utils.config import Config

WATCH_STATUSES = ("plan_to_watch", "watching", "completed", "on_hold")


class UserManager:
    def __init__(self, user_id: str = "default", base_dir: Path = None):
        self.user_id = user_id
        self.user_dir = (base_dir or Config.USERS_DIR) / user_id
        self.user_dir.mkdir(parents=True, exist_ok=True)
        self.ratings_file = self.user_dir / "ratings.json"
        self.watchlist_file = self.user_dir / "watchlist.json"
        self.progress_file = self.user_dir / "progress.json"
        self.preferences_file = self.user_dir / "preferences.json"

    # ---------- storage ----------
    @staticmethod
    def _load_json(path: Path, default: Any) -> Any:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return default

    @staticmethod
    def _save_json(path: Path, data: Any) -> None:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def _now() -> str:
        return datetime.now().isoformat(timespec="seconds")

    # ---------- ratings ----------
    def get_ratings(self) -> Dict[str, dict]:
        return self._load_json(self.ratings_file, {})

    def add_rating(self, item_id: str, rating: float) -> None:
        if not 1 <= rating <= 5:
            raise ValueError("rating must be between 1 and 5")
        ratings = self.get_ratings()
        ratings[str(item_id)] = {"rating": float(rating), "date": self._now()}
        self._save_json(self.ratings_file, ratings)

    def liked_items(self, min_rating: float = 4) -> list:
        return [i for i, r in self.get_ratings().items() if r.get("rating", 0) >= min_rating]

    # ---------- watchlist ----------
    def get_watchlist(self) -> Dict[str, dict]:
        return self._load_json(self.watchlist_file, {})

    def add_to_watchlist(self, item_id: str, status: str = "plan_to_watch", notes: str = "") -> None:
        if status not in WATCH_STATUSES:
            raise ValueError(f"status must be one of {WATCH_STATUSES}")
        watchlist = self.get_watchlist()
        watchlist[str(item_id)] = {"status": status, "notes": notes, "added": self._now()}
        self._save_json(self.watchlist_file, watchlist)

    def update_status(self, item_id: str, status: str) -> None:
        if status not in WATCH_STATUSES:
            raise ValueError(f"status must be one of {WATCH_STATUSES}")
        watchlist = self.get_watchlist()
        if str(item_id) in watchlist:
            watchlist[str(item_id)]["status"] = status
            watchlist[str(item_id)]["updated"] = self._now()
            self._save_json(self.watchlist_file, watchlist)

    def remove_from_watchlist(self, item_id: str) -> None:
        watchlist = self.get_watchlist()
        if watchlist.pop(str(item_id), None) is not None:
            self._save_json(self.watchlist_file, watchlist)

    # ---------- progress ----------
    def get_progress(self) -> Dict[str, dict]:
        return self._load_json(self.progress_file, {})

    def update_progress(self, item_id: str, progress: float) -> None:
        data = self.get_progress()
        data[str(item_id)] = {"progress": max(0.0, min(100.0, float(progress))), "date": self._now()}
        self._save_json(self.progress_file, data)

    # ---------- preferences ----------
    def get_preferences(self) -> Dict[str, Any]:
        return self._load_json(self.preferences_file, {"content_types": [], "genres": []})

    def save_preferences(self, preferences: Dict[str, Any]) -> None:
        self._save_json(self.preferences_file, preferences)
