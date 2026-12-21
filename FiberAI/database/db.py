"""طبقة SQLite: إنشاء الجداول والاتصال."""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "fiberai.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS experiments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    process     TEXT NOT NULL,
    raw_material TEXT,
    params_json TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    results_json TEXT,
    analysis_json TEXT,
    notes       TEXT DEFAULT '',
    parent_id   INTEGER,
    kind        TEXT DEFAULT 'steady'
);
CREATE TABLE IF NOT EXISTS templates (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    created_at  TEXT NOT NULL,
    params_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quiz_results (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at  TEXT NOT NULL,
    score       REAL NOT NULL,
    total       INTEGER NOT NULL
);
"""


def db_path() -> Path:
    return Path(os.environ.get("FIBERAI_DB", DEFAULT_DB))


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    p = Path(path) if path else db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con
