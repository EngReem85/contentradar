"""Statistics and Plotly charts for the analytics page."""

from typing import Optional

import pandas as pd

from src.processing.cleaner import DataCleaner


class Dashboard:
    def __init__(self, df: pd.DataFrame):
        self.df = df if df is not None else pd.DataFrame()

    def get_stats(self) -> dict:
        df = self.df
        stats = {
            "total_items": int(len(df)),
            "content_types": df["content_type"].value_counts().to_dict() if "content_type" in df else {},
            "sources": df["source"].value_counts().to_dict() if "source" in df else {},
            "avg_popularity": float(df["popularity"].mean()) if "popularity" in df and len(df) else 0.0,
        }
        if "genres" in df:
            cleaner = DataCleaner()
            genres = df["genres"].apply(cleaner.normalize_genres).explode().dropna()
            stats["top_genres"] = genres.value_counts().head(10).to_dict()
        return stats

    def create_content_distribution_chart(self):
        if "content_type" not in self.df or self.df.empty:
            return None
        import plotly.express as px

        counts = self.df["content_type"].value_counts().reset_index()
        counts.columns = ["content_type", "count"]
        return px.pie(counts, names="content_type", values="count", hole=0.4,
                      title="Content by type")

    def create_popularity_chart(self, top_n: int = 10):
        if "popularity" not in self.df or self.df.empty:
            return None
        import plotly.express as px

        top = self.df.nlargest(top_n, "popularity")[["title", "popularity", "content_type"]]
        fig = px.bar(top.iloc[::-1], x="popularity", y="title", color="content_type",
                     orientation="h", title=f"Top {top_n} by popularity (0-100 within each source)")
        fig.update_layout(yaxis_title="", xaxis_title="Popularity")
        return fig

    def create_genre_chart(self, top_n: int = 10) -> Optional[object]:
        stats = self.get_stats()
        genres = stats.get("top_genres")
        if not genres:
            return None
        import plotly.express as px

        data = pd.DataFrame({"genre": list(genres)[:top_n], "count": list(genres.values())[:top_n]})
        return px.bar(data, x="genre", y="count", title="Top genres")
