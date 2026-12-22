import json
import os
import sqlite3
import time
from alert_utils import fingerprint

DB_PATH = os.getenv("OBSERVABILITY_DB_PATH", "observability.sqlite3")
TTL_SECONDS = int(os.getenv("ALERT_CACHE_TTL_SECONDS", "300"))

def _connect():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS analysis_cache (
            fingerprint TEXT PRIMARY KEY,
            result_json TEXT NOT NULL,
            created_at INTEGER NOT NULL
        )
    """)
    return conn

def get_cached_analysis(alert: dict):
    key = fingerprint(alert)
    with _connect() as conn:
        row = conn.execute(
            "SELECT result_json, created_at FROM analysis_cache WHERE fingerprint = ?",
            (key,),
        ).fetchone()
        if row is None:
            return None
        if int(time.time()) - row[1] > TTL_SECONDS:
            conn.execute("DELETE FROM analysis_cache WHERE fingerprint = ?", (key,))
            return None
        return json.loads(row[0])

def save_cached_analysis(alert: dict, result: dict):
    with _connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO analysis_cache(fingerprint, result_json, created_at) VALUES (?, ?, ?)",
            (fingerprint(alert), json.dumps(result, ensure_ascii=False), int(time.time())),
        )
