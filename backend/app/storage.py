"""Explicitly reviewed synthetic records only; SQLite locally, PostgreSQL via DATABASE_URL."""
import json
import os
import sqlite3
from pathlib import Path

def persist(record_id, source_name, record, reviewed_at):
    payload = json.dumps(record, ensure_ascii=False)
    database_url = os.getenv("DATABASE_URL", "").strip()
    if database_url:
        import psycopg
        with psycopg.connect(database_url) as conn:
            with conn.cursor() as cur:
                cur.execute("""CREATE TABLE IF NOT EXISTS reviewed_records (
                    id TEXT PRIMARY KEY, source_name TEXT NOT NULL, record_json JSONB NOT NULL,
                    reviewed_at TIMESTAMPTZ NOT NULL)""")
                cur.execute("INSERT INTO reviewed_records VALUES (%s,%s,%s::jsonb,%s)",
                            (record_id,source_name,payload,reviewed_at))
        return "postgresql"
    path = Path(os.getenv("SQLITE_PATH","data/reviewed.db"))
    path.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS reviewed_records (
            id TEXT PRIMARY KEY, source_name TEXT NOT NULL, record_json TEXT NOT NULL, reviewed_at TEXT NOT NULL)""")
        conn.execute("INSERT INTO reviewed_records VALUES (?,?,?,?)",(record_id,source_name,payload,reviewed_at))
    return "sqlite"
