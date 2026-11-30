"""Shared PostgreSQL connection helpers for the database layer."""

import importlib
import os

# Used when no DATABASE_URL is set, i.e. on your laptop.
LOCAL_DSN = "postgresql://Manas@localhost:5432/manas_ufc_pred_machine"


def database_url():
    """Which database to use.

    DATABASE_URL (or UFC_DATABASE_URL) is set on Render and in GitHub Actions to the
    hosted Neon database. Locally nothing is set, so your laptop database is used.
    Never write the hosted URL into this file: it contains the password and the repo is public.
    """
    return os.getenv("DATABASE_URL") or os.getenv("UFC_DATABASE_URL") or LOCAL_DSN


def get_connection(dsn=None):
    """Return a psycopg2 connection using the project database settings."""
    try:
        psycopg2 = importlib.import_module("psycopg2")
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "psycopg2 is not installed. Install it with 'pip install psycopg2-binary' or add it to your environment."
        ) from exc

    return psycopg2.connect(dsn or database_url())
