"""Find which skills (leadership, marketing, ...) a piece of content relates to.

Skills are defined as JSON files in data/skills/. Matching is keyword based:
the skill name, its Arabic name and its sub-skills. KeyBERT is used to suggest
extra keywords from a description when it is installed.
"""

import json
import logging
import re
from typing import Dict, List

from src.utils.config import Config

logger = logging.getLogger(__name__)


class SkillExtractor:
    def __init__(self, skills_dir=None):
        self.skills_dir = skills_dir or Config.SKILLS_DIR
        self.skills_db: Dict[str, dict] = {}
        self.skill_keywords: Dict[str, List[str]] = {}
        self._load()

    def _load(self) -> None:
        if not self.skills_dir.exists():
            return
        for path in sorted(self.skills_dir.glob("*.json")):
            try:
                skill = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as e:
                logger.warning(f"Skipping {path.name}: {e}")
                continue
            name = skill.get("skill_name") or path.stem
            skill_id = skill.get("skill_id") or path.stem
            self.skills_db[skill_id] = skill
            keywords = [name, skill.get("skill_name_ar", "")] + list(skill.get("sub_skills", []))
            self.skill_keywords[skill_id] = [k.lower() for k in keywords if k]

    @staticmethod
    def _contains(text: str, keyword: str) -> bool:
        # Whole-word match for Latin keywords; plain substring for Arabic
        if re.search(r"[a-z0-9]", keyword):
            return re.search(rf"\b{re.escape(keyword)}\b", text) is not None
        return keyword in text

    def extract_skills_from_text(self, text: str, min_matches: int = 1) -> List[dict]:
        """Return matching skills sorted by number of keyword matches."""
        if not text or not text.strip() or not self.skill_keywords:
            return []
        lowered = text.lower()
        found = []
        for skill_id, keywords in self.skill_keywords.items():
            matches = [k for k in keywords if self._contains(lowered, k)]
            if len(matches) >= min_matches:
                skill = self.skills_db.get(skill_id, {})
                found.append({
                    "skill_id": skill_id,
                    "skill_name": skill.get("skill_name", skill_id),
                    "skill_name_ar": skill.get("skill_name_ar", ""),
                    "matches": matches,
                    "score": len(matches) / len(keywords),
                })
        return sorted(found, key=lambda s: (-len(s["matches"]), s["skill_name"]))

    def tag_dataframe(self, df, text_columns=("title", "description")):
        """Add a "skills" column (comma-separated skill ids) to a DataFrame."""
        df = df.copy()
        texts = df[list(text_columns)].fillna("").astype(str).agg(" ".join, axis=1)
        df["skills"] = [",".join(s["skill_id"] for s in self.extract_skills_from_text(t)) for t in texts]
        return df

    def suggest_keywords(self, text: str, top_n: int = 5) -> List[str]:
        """Key phrases from a text using KeyBERT, if installed."""
        try:
            from keybert import KeyBERT
        except ImportError:
            return []
        if not text:
            return []
        model = KeyBERT()
        return [kw for kw, _ in model.extract_keywords(text, top_n=top_n)]
