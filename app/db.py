import json
import sqlite3
from contextlib import contextmanager

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY, query TEXT, settings TEXT, status TEXT,
  started_at TEXT, finished_at TEXT, error TEXT, row_count INTEGER DEFAULT 0,
  log TEXT DEFAULT '', verdict TEXT, health TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS places (
  id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL,
  title TEXT, category TEXT, address TEXT, phone TEXT, phone_norm TEXT, phone_valid INTEGER,
  website TEXT, review_count INTEGER, rating REAL, open_hours TEXT, email TEXT, link TEXT
);
CREATE INDEX IF NOT EXISTS idx_places_run ON places(run_id);
"""


def init():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with conn() as c:
        c.executescript(SCHEMA)


@contextmanager
def conn():
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def run_to_dict(r):
    d = dict(r)
    d["settings"] = json.loads(d["settings"] or "{}")
    d["health"] = json.loads(d["health"]) if d.get("health") else None
    return d


def update_run(run_id, **fields):
    if "health" in fields and not isinstance(fields["health"], str):
        fields["health"] = json.dumps(fields["health"])
    cols = ", ".join(f"{k}=?" for k in fields)
    with conn() as c:
        c.execute(f"UPDATE runs SET {cols} WHERE id=?", [*fields.values(), run_id])
