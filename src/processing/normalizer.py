"""Make data from different sources comparable and ready to save."""

import pandas as pd

from src.processing.cleaner import DataCleaner

REQUIRED_COLUMNS = {
    "id": "", "title": "", "description": "", "content_type": "", "source": "",
    "genres": "", "popularity": 0.0, "release_date": "", "image": "", "url": "", "language": "",
}

CONTENT_TYPE_ALIASES = {"tv": "series", "show": "series", "video": "youtube", "audio": "podcast"}


class DataNormalizer:
    def __init__(self):
        self.cleaner = DataCleaner()

    def normalize_popularity(self, df: pd.DataFrame) -> pd.Series:
        """Scale popularity to 0-100 within each source.

        Raw values are not comparable (TMDB score vs YouTube views vs AniList members),
        so each source is ranked on its own: 100 = most popular in that source.
        """
        if df.empty:
            return pd.Series(dtype=float)
        pop = pd.to_numeric(df["popularity"], errors="coerce").fillna(0.0)
        return (pop.groupby(df["source"]).rank(pct=True) * 100).round(1)

    def normalize_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        for col, default in REQUIRED_COLUMNS.items():
            if col not in df.columns:
                df[col] = default

        df["content_type"] = (df["content_type"].fillna("").astype(str).str.lower().str.strip()
                              .replace(CONTENT_TYPE_ALIASES))
        df["source"] = df["source"].fillna("unknown").astype(str).str.lower()
        df["raw_popularity"] = pd.to_numeric(df["popularity"], errors="coerce").fillna(0.0)
        df["popularity"] = self.normalize_popularity(df)

        dates = pd.to_datetime(df["release_date"], errors="coerce")
        df["release_year"] = dates.dt.year.astype("Int64")

        # Store genres as "a,b" so the CSV stays readable
        df["genres"] = df["genres"].apply(lambda g: ",".join(self.cleaner.normalize_genres(g)))

        return df.reset_index(drop=True)
