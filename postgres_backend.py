"""PostgreSQL backend for the fixed SQL statements used by TalentLens."""
import re
import sqlite3
from types import SimpleNamespace
import psycopg


class Row(dict):
    def __iter__(self):
        return iter(self.values())

    def __getitem__(self, key):
        if isinstance(key, int):
            return tuple(self.values())[key]
        return super().__getitem__(key)


def rows(cursor):
    names = [c.name for c in cursor.description or ()]
    return lambda values: Row(zip(names, values))


class Postgres:
    def __init__(self, url):
        self.raw = psycopg.connect(url, autocommit=True, row_factory=rows,
                                   connect_timeout=12, prepare_threshold=None)

    def initialize(self, root):
        with self.raw.transaction():
            self.raw.execute("SELECT pg_advisory_xact_lock(3068)")
            self.raw.execute((root / "postgres.sql").read_text(encoding="utf8"))

    def close(self):
        self.raw.close()

    def commit(self):
        self.raw.execute("COMMIT")

    def rollback(self):
        self.raw.execute("ROLLBACK")

    def executemany(self, sql, values):
        with self.raw.cursor() as cur:
            cur.executemany(sql.replace("?", "%s"), values)

    def execute(self, sql, params=()):
        if sql == "BEGIN IMMEDIATE":
            self.raw.execute("BEGIN")
            return self.raw.execute("SELECT pg_advisory_xact_lock(3068)")
        sql = sql.strip().replace("?", "%s")
        sql = sql.replace("attempts=attempts+1", "attempts=login_limits.attempts+1")
        sql = sql.replace("max(coalesce(", "greatest(coalesce(")
        sql = sql.replace("ORDER BY score DESC", "ORDER BY score DESC NULLS LAST")
        if sql.startswith("INSERT OR IGNORE INTO retired_jobs"):
            sql = sql.replace("INSERT OR IGNORE", "INSERT") + " ON CONFLICT DO NOTHING"
        if re.match(r"INSERT\s+INTO\s+(users|jobs|applications)\b", sql, re.I):
            # A duplicate upload must not abort the rest of the batch.
            try:
                with self.raw.transaction():
                    cur = self.raw.execute(sql + " RETURNING id", params)
                    return SimpleNamespace(lastrowid=cur.fetchone()[0], rowcount=1)
            except psycopg.errors.UniqueViolation as exc:
                raise sqlite3.IntegrityError("Duplicate record") from exc
        return self.raw.execute(sql, params) if params else self.raw.execute(sql)
