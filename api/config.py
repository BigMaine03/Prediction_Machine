"""Settings read from environment variables.

UFC_DATABASE_URL  PostgreSQL DSN. If unset, Database/db.py's default is used.
UFC_DEMO_MODE     "1" to serve built-in sample data with no database or models.
                  Handy for front-end work and for a public demo deployment.
UFC_CORS_ORIGINS  Comma-separated origins allowed to call the API.
UFC_USE_HYBRID    "1" to use the hybrid win model (same as predict_card.py --hybrid).
UFC_HOSTED        "1" on the hosted server: card predictions are read from the
                  card_predictions table (filled by jobs/refresh.py) instead of
                  scraping and running models on each visit.
UFC_CARD_CACHE_SECONDS  How long a card prediction is reused before re-running the models.
"""

import os

DATABASE_URL = os.getenv("UFC_DATABASE_URL") or None
HOSTED = os.getenv("UFC_HOSTED", "0").strip().lower() in ("1", "true", "yes")
DEMO_MODE = os.getenv("UFC_DEMO_MODE", "0").strip().lower() in ("1", "true", "yes")
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("UFC_CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]
USE_HYBRID = os.getenv("UFC_USE_HYBRID", "0").strip().lower() in ("1", "true", "yes")
CARD_CACHE_SECONDS = int(os.getenv("UFC_CARD_CACHE_SECONDS", "1800"))
