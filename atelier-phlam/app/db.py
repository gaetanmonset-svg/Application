"""Accès SQLite (bibliothèque standard, aucune dépendance)."""
import sqlite3
from datetime import datetime
from pathlib import Path

from flask import current_app, g

SCHEMA_VERSION = 2

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY,
    ref TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    team_code TEXT,
    lead TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'preparation',
    date_start TEXT,
    date_target TEXT,
    date_end TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS project_events (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    at TEXT NOT NULL,
    author TEXT NOT NULL DEFAULT '',
    type TEXT NOT NULL,          -- created | status | edit | comment | link
    text TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_pevents_proj ON project_events(project_id);

CREATE TABLE IF NOT EXISTS ref_items (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL,
    code TEXT NOT NULL,
    label TEXT NOT NULL,
    color TEXT NOT NULL DEFAULT '#868e96',
    sort INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    UNIQUE(kind, code)
);

CREATE TABLE IF NOT EXISTS requests (
    id INTEGER PRIMARY KEY,
    ref TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    team_code TEXT NOT NULL,
    requester TEXT NOT NULL,
    requester_email TEXT NOT NULL DEFAULT '',
    service_code TEXT NOT NULL,
    kind TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'normale',
    status TEXT NOT NULL DEFAULT 'nouvelle',
    assignee TEXT NOT NULL DEFAULT '',
    date_requested TEXT NOT NULL,
    date_wanted TEXT,
    date_done TEXT,
    est_hours REAL NOT NULL DEFAULT 0,
    spent_hours REAL NOT NULL DEFAULT 0,
    material_cost REAL NOT NULL DEFAULT 0,
    project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_requests_status ON requests(status);
CREATE INDEX IF NOT EXISTS idx_requests_team ON requests(team_code);

CREATE TABLE IF NOT EXISTS request_events (
    id INTEGER PRIMARY KEY,
    request_id INTEGER NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
    at TEXT NOT NULL,
    author TEXT NOT NULL DEFAULT '',
    type TEXT NOT NULL,          -- comment | status | time | created | edit | link
    text TEXT NOT NULL DEFAULT '',
    hours REAL NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_revents_req ON request_events(request_id);

CREATE TABLE IF NOT EXISTS investments (
    id INTEGER PRIMARY KEY,
    ref TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    justification TEXT NOT NULL DEFAULT '',
    year INTEGER NOT NULL,
    team_code TEXT,
    service_code TEXT,
    category_code TEXT NOT NULL,
    funding_code TEXT NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 1,
    unit_price_ht REAL NOT NULL DEFAULT 0,
    vat_rate REAL NOT NULL DEFAULT 20,
    priority TEXT NOT NULL DEFAULT 'P2',
    status TEXT NOT NULL DEFAULT 'propose',
    owner TEXT NOT NULL DEFAULT '',
    supplier TEXT NOT NULL DEFAULT '',
    quote_ref TEXT NOT NULL DEFAULT '',
    expected_date TEXT,
    project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_inv_year ON investments(year);

CREATE TABLE IF NOT EXISTS investment_events (
    id INTEGER PRIMARY KEY,
    investment_id INTEGER NOT NULL REFERENCES investments(id) ON DELETE CASCADE,
    at TEXT NOT NULL,
    author TEXT NOT NULL DEFAULT '',
    type TEXT NOT NULL,
    text TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_ievents_inv ON investment_events(investment_id);

CREATE TABLE IF NOT EXISTS investment_requests (
    investment_id INTEGER NOT NULL REFERENCES investments(id) ON DELETE CASCADE,
    request_id INTEGER NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
    PRIMARY KEY (investment_id, request_id)
);

CREATE TABLE IF NOT EXISTS budgets (
    year INTEGER NOT NULL,
    funding_code TEXT NOT NULL,
    amount REAL NOT NULL DEFAULT 0,
    PRIMARY KEY (year, funding_code)
);
"""


def now_iso():
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


def connect(path):
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, detect_types=0, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if path != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
    return conn


def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _migrate(conn):
    """Met à niveau une base créée par une version précédente (sans perte)."""
    for table in ("requests", "investments"):
        cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        if "project_id" not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN project_id INTEGER "
                         "REFERENCES projects(id) ON DELETE SET NULL")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_requests_project ON requests(project_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_inv_project ON investments(project_id)")


def init_schema(conn):
    conn.executescript(SCHEMA)
    _migrate(conn)
    conn.execute(
        "INSERT OR REPLACE INTO meta(key, value) VALUES ('schema_version', ?)",
        (str(SCHEMA_VERSION),),
    )
    conn.commit()


def seed_referentials(conn, instance):
    """Insère les référentiels de la config s'ils n'existent pas encore.

    N'écrase jamais une modification faite depuis l'interface.
    """
    for kind, items in (instance.get("referentials") or {}).items():
        for i, it in enumerate(items):
            conn.execute(
                "INSERT OR IGNORE INTO ref_items(kind, code, label, color, sort, active) "
                "VALUES (?,?,?,?,?,1)",
                (kind, it["code"], it["label"], it.get("color", "#868e96"), i),
            )
    conn.commit()


def rows(cur):
    return [dict(r) for r in cur.fetchall()]


def row(cur):
    r = cur.fetchone()
    return dict(r) if r else None
