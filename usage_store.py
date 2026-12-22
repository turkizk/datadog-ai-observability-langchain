import os
import sqlite3
from datetime import datetime, timezone

DB_PATH = os.getenv("OBSERVABILITY_DB_PATH", "observability.sqlite3")

def _connect():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS model_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            input_tokens INTEGER NOT NULL,
            output_tokens INTEGER NOT NULL
        )
    """)
    return conn

def record_usage(input_tokens: int, output_tokens: int):
    with _connect() as conn:
        conn.execute(
            "INSERT INTO model_usage(created_at, input_tokens, output_tokens) VALUES (?, ?, ?)",
            (datetime.now(timezone.utc).isoformat(), input_tokens, output_tokens),
        )

def usage_summary():
    with _connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(input_tokens),0), COALESCE(SUM(output_tokens),0) FROM model_usage"
        ).fetchone()
    return {
        "ai_analyses": row[0],
        "input_tokens": row[1],
        "output_tokens": row[2],
        "currency_cost": None,
        "note": "Token totals are tracked. Add current model pricing separately for currency estimates.",
    }
