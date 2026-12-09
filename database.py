"""Request-scoped SQLite connections and short write transactions."""
from contextlib import contextmanager
from pathlib import Path
import os
import sqlite3

from flask import current_app, g

ROOT = Path(__file__).resolve().parent


def db():
    if "db" not in g:
        if os.getenv("DATABASE_URL") and not current_app.testing:
            from postgres_backend import Postgres
            g.db = Postgres(os.environ["DATABASE_URL"])
            return g.db
        conn = sqlite3.connect(current_app.config["DATABASE"], timeout=15, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA secure_delete=ON")
        g.db = conn
    return g.db


def initialize():
    conn = db()
    if not isinstance(conn, sqlite3.Connection):
        return conn.initialize(ROOT)
    conn.execute("PRAGMA journal_mode=WAL")
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version in (0, 1):
        conn.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
    elif version != 2:
        raise RuntimeError("This application cannot open that database schema version.")


    # Older databases use reusable SQLite row IDs. Keep old job links retired.
    conn.execute("CREATE TABLE IF NOT EXISTS retired_jobs (highest INTEGER PRIMARY KEY)")


def next_job_id(conn):
    """Call inside the same write transaction as the job insert."""
    return conn.execute("""
        SELECT max(coalesce((SELECT max(id) FROM jobs),0),
                   coalesce((SELECT max(highest) FROM retired_jobs),0)) + 1
    """).fetchone()[0]


def close_db(_err=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


@contextmanager
def transaction():
    conn = db()
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
