# ContentRadar: Smart Content Recommendation System

ContentRadar recommends movies, series, YouTube videos, podcasts and anime from one place. Describe what you want in English or Arabic ("space adventure", "قصص عن القيادة") and it finds matching content, mixing semantic similarity with popularity and your saved preferences. It also links content to skills you want to build, such as leadership or marketing.

## How it works

1. **Collect** (`scripts/collect_data.py`): pulls items from TMDB (movies, series), YouTube, the iTunes podcast directory and AniList (anime) into one format.
2. **Clean and normalize** (`scripts/process_data.py`): strips HTML, cleans titles, normalizes genres and content types, and rescales popularity to 0–100 within each source so a TMDB score and a YouTube view count become comparable.
3. **Embed** (`scripts/generate_embeddings.py`): turns each item (title, genres, type, description) into a vector with a multilingual sentence-transformers model. If that model isn't installed or can't be downloaded, it falls back to a TF-IDF + SVD model that works offline.
4. **Recommend** (`src/recommender/`): a hybrid score = 75% semantic similarity + 15% popularity + 10% match with your preferred types and genres, then MMR (Maximal Marginal Relevance) re-ranking so the results don't all look the same.
5. **Explore**: a Streamlit app with pages for home, search, recommendations, analytics, watchlist, profile and skills.

```mermaid
flowchart LR
    subgraph Sources
        A1[TMDB<br/>movies & series]
        A2[YouTube]
        A3[iTunes<br/>podcasts]
        A4[AniList<br/>anime]
    end
    Sources --> B[Clean & normalize<br/>popularity 0–100 per source]
    B --> C[Embed<br/>multilingual sentence-transformers<br/>or TF-IDF + SVD offline]
    C --> D[Hybrid score<br/>75% semantic · 15% popularity · 10% preferences]
    D --> E[MMR re-ranking<br/>diverse results]
    E --> F[Streamlit app<br/>search · recommendations · analytics · skills]
```

## Run locally

```bash
pip install -r requirements.txt
pip install sentence-transformers      # optional, better (multilingual) recommendations
cp .env.example .env                   # optional API keys

python scripts/collect_data.py
python scripts/process_data.py
python scripts/generate_embeddings.py
python main.py                         # or: streamlit run ui/app.py
```

TMDB and YouTube need free API keys in `.env`. AniList and iTunes podcasts work without keys, so the app runs even with no keys at all.

## Features

- **Recommendations**: free-text search in Arabic or English, filter by content type, and "picked for you" from the items you rated highly (`recommend_similar()` also gives "more like this" for any item).
- **Watchlist and profile**: rate items (1–5 stars) and save them, track status (plan to watch, watching, completed, on hold), ratings and preferences, stored locally as JSON.
- **Analytics**: content by type, top items by popularity, top genres (Plotly).
- **Skills**: skill definitions in `data/skills/*.json` (English and Arabic names, sub-skills, example scenes); the extractor tags content that relates to each skill.

## Project structure

```
main.py                     # entry point, launches the Streamlit app
scripts/                    # collect, process and embed
src/
├── collectors/             # TMDB, YouTube, iTunes podcasts, AniList
├── processing/             # cleaner, normalizer, embedder
├── recommender/            # hybrid recommender, MMR re-ranking
├── skills/                 # skill extractor
├── analytics/              # dashboard stats and charts
├── user/                   # watchlist, ratings, preferences
└── utils/config.py         # paths, keys, weights
ui/                         # Streamlit app: pages/ and components/
data/skills/                # skill definitions
tests/                      # pytest suite
```

## Tests

```bash
pytest -q
```

Covers the collectors, cleaning, skill extraction, and the MMR and hybrid recommenders. Tests run on every push with GitHub Actions.

## Tech stack

Python · Streamlit · sentence-transformers · scikit-learn · pandas · NumPy · Plotly · pytest

## License

AGPL-3.0, see [LICENSE](LICENSE).
