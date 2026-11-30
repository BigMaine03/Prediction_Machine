"""Stored card predictions, written by jobs/refresh.py and read by the hosted API.

The hosted server is too small to scrape UFCStats and run every model on each
visit, so a scheduled job does that work and saves the finished card here.
"""

CREATE_CARD_PREDICTIONS = """
CREATE TABLE IF NOT EXISTS card_predictions (
    event_url    TEXT PRIMARY KEY,
    list_index   INTEGER NOT NULL,          -- 0 = next event on UFCStats' upcoming list
    headline     TEXT,
    event_date   TEXT,
    location     TEXT,
    payload      JSONB NOT NULL,            -- the API's CardPrediction, ready to serve
    generated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS card_predictions_list_index ON card_predictions (list_index);
"""


def create_prediction_tables(connection):
    with connection.cursor() as cursor:
        cursor.execute(CREATE_CARD_PREDICTIONS)
    connection.commit()


if __name__ == "__main__":
    import os
    import sys

    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from Database.db import get_connection

    conn = get_connection()
    try:
        create_prediction_tables(conn)
        print("card_predictions table ready.")
    finally:
        conn.close()
