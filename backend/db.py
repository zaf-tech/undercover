"""The UnderCover database: SQLite, seeded from the business data in data/."""

import json
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DATA = Path(__file__).parent.parent / "data"
DEFAULT_DB = Path(__file__).parent / "undercover.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS claims (
    claim_id TEXT PRIMARY KEY,
    position INTEGER NOT NULL,
    status TEXT NOT NULL,
    record TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS policies (
    policy_id TEXT PRIMARY KEY,
    record TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS customers (
    customer_id TEXT PRIMARY KEY,
    record TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS handlers (
    handler_id TEXT PRIMARY KEY,
    record TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS documents (name TEXT PRIMARY KEY, content TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS decisions (
    claim_id TEXT PRIMARY KEY,
    decision TEXT NOT NULL,
    payout REAL NOT NULL,
    reasons TEXT NOT NULL,
    policy_section TEXT NOT NULL,
    decided_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS signoffs (
    claim_id TEXT PRIMARY KEY,
    handler_id TEXT NOT NULL,
    signed_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS payments (
    claim_id TEXT PRIMARY KEY,
    amount REAL NOT NULL,
    paid_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS steps (
    step_id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    text TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

TABLES = [
    "claims",
    "policies",
    "customers",
    "handlers",
    "documents",
    "decisions",
    "signoffs",
    "payments",
    "steps",
]

# The only files the seed reads. data/evals/ and data/security/ are never loaded.
SEED_FILES = [
    "claims.json",
    "policies.json",
    "customers.json",
    "handlers.json",
    "plans.json",
    "company.json",
    "policy_wording.md",
]


def db_path() -> Path:
    """Return the database file: UNDERCOVER_DB if set, or backend/undercover.db."""
    return Path(os.getenv("UNDERCOVER_DB") or DEFAULT_DB)


def connect() -> sqlite3.Connection:
    """Open a connection to the database."""
    conn = sqlite3.connect(db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def now() -> str:
    """Return the current UTC time as an ISO timestamp."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def read(name: str) -> str:
    """Read one of the seed files from data/."""
    return (DATA / name).read_text(encoding="utf-8")


def load(name: str) -> Any:
    """Read and parse one of the JSON seed files from data/."""
    return json.loads(read(name))


def seed(conn: sqlite3.Connection) -> None:
    """Load the business data into an empty database."""
    claims = load("claims.json")
    conn.executemany(
        "INSERT INTO claims VALUES (?, ?, 'waiting', ?)",
        [
            (claim["claim_id"], position, json.dumps(claim))
            for position, claim in enumerate(claims)
        ],
    )
    for table, key in [
        ("policies", "policy_id"),
        ("customers", "customer_id"),
        ("handlers", "handler_id"),
    ]:
        conn.executemany(
            f"INSERT INTO {table} VALUES (?, ?)",  # noqa: S608
            [(row[key], json.dumps(row)) for row in load(f"{table}.json")],
        )
    conn.executemany(
        "INSERT INTO documents VALUES (?, ?)",
        [
            ("plans", read("plans.json")),
            ("company", read("company.json")),
            ("policy_wording", read("policy_wording.md")),
        ],
    )


def init_db() -> None:
    """Create the tables, and seed them if the database is empty."""
    with connect() as conn:
        conn.executescript(SCHEMA)
        if conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 0:
            seed(conn)
    conn.close()


def reset_db() -> None:
    """Drop every table and seed the database again from data/."""
    with connect() as conn:
        for table in TABLES:
            conn.execute(f"DROP TABLE IF EXISTS {table}")
    conn.close()
    init_db()
