"""Text and field cleaning for collected content."""

import ast
import html
import re
from typing import Iterable, List

import pandas as pd

TAG_RE = re.compile(r"<[^>]+>")
SPACE_RE = re.compile(r"\s+")
TRAILING_YEAR_RE = re.compile(r"\s*\(\d{4}\)\s*$")


class DataCleaner:
    def clean_html(self, text) -> str:
        """Strip HTML tags and entities and collapse whitespace."""
        if text is None or (isinstance(text, float) and pd.isna(text)):
            return ""
        text = TAG_RE.sub(" ", str(text))
        text = html.unescape(text)
        return SPACE_RE.sub(" ", text).strip()

    def clean_title(self, title) -> str:
        """Clean a title and drop a trailing year such as "Movie (2024)"."""
        title = self.clean_html(title)
        return TRAILING_YEAR_RE.sub("", title).strip()

    def parse_genres(self, value) -> List[str]:
        """Accept a list, a "['a', 'b']" string or an "a,b" string."""
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return []
        if isinstance(value, (list, tuple)):
            items = value
        else:
            text = str(value).strip()
            if text.startswith("["):
                try:
                    items = ast.literal_eval(text)
                except (ValueError, SyntaxError):
                    items = text.strip("[]").split(",")
            else:
                items = re.split(r"[,|]", text)
        return [str(g).strip().strip("'\"") for g in items if str(g).strip()]

    def normalize_genres(self, genres: Iterable) -> List[str]:
        """Lowercase, trim and de-duplicate genres, keeping their order."""
        seen, out = set(), []
        for g in self.parse_genres(genres):
            g = g.lower().strip()
            if g and g not in seen:
                seen.add(g)
                out.append(g)
        return out

    def clean_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()

        if "title" in df.columns:
            df["title"] = df["title"].apply(self.clean_title)
            df = df[df["title"] != ""]

        if "description" in df.columns:
            df["description"] = df["description"].apply(self.clean_html)

        if "genres" in df.columns:
            df["genres"] = df["genres"].apply(self.normalize_genres)

        if "popularity" in df.columns:
            df["popularity"] = pd.to_numeric(df["popularity"], errors="coerce").fillna(0.0).astype(float)

        for col in ("image", "url", "language", "release_date"):
            if col in df.columns:
                df[col] = df[col].fillna("").astype(str)

        if "id" in df.columns:
            df = df.drop_duplicates(subset=["id"])

        return df.reset_index(drop=True)
