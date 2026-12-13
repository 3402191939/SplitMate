#!/usr/bin/env python3
"""Apply pending SQL migrations from backend/migrations, in filename order.

Running this twice is a no-op: applied filenames are recorded in a
schema_migrations table, and only files not yet recorded are applied. There
are no downgrades -- a mistake is corrected by a new migration, not by
editing or removing an old one. See docs/conventions.md.
"""

import os
import sys
from pathlib import Path

import psycopg

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"


def applied_versions(conn: psycopg.Connection) -> set[str]:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version    TEXT PRIMARY KEY,
            applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    conn.commit()
    rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
    return {row[0] for row in rows}


def pending_migrations(applied: set[str]) -> list[Path]:
    return [f for f in sorted(MIGRATIONS_DIR.glob("*.sql")) if f.name not in applied]


def apply_migration(conn: psycopg.Connection, path: Path) -> None:
    with conn.transaction():
        conn.execute(path.read_text())
        conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (path.name,))
    print(f"applied {path.name}")


def run_migrations(dsn: str) -> None:
    with psycopg.connect(dsn) as conn:
        applied = applied_versions(conn)
        reconcile_expense_rename(conn, applied)
        pending = pending_migrations(applied)
        if not pending:
            print("no pending migrations")
            return
        for path in pending:
            apply_migration(conn, path)


def reconcile_expense_rename(conn: psycopg.Connection, applied: set[str]) -> None:
    """Recognize the identical expense migration previously used for local integration."""
    old = "0005-1_create_expenses.sql"
    new = "0006_create_expenses.sql"
    if old not in applied or new in applied:
        return
    expected = {
        ("expenses", "id", "integer"),
        ("expenses", "group_id", "integer"),
        ("expenses", "description", "text"),
        ("expenses", "amount_cents", "integer"),
        ("expenses", "payer_id", "integer"),
        ("expenses", "created_by", "integer"),
        ("expenses", "created_at", "timestamp with time zone"),
        ("expenses", "updated_at", "timestamp with time zone"),
        ("expense_splits", "expense_id", "integer"),
        ("expense_splits", "user_id", "integer"),
        ("expense_splits", "share_cents", "integer"),
    }
    with conn.transaction():
        rows = conn.execute(
            "SELECT table_name, column_name, data_type FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name IN (%s, %s)",
            ("expenses", "expense_splits"),
        ).fetchall()
        if not expected <= set(rows):
            raise RuntimeError("Legacy expense schema differs; migration history was not changed")
        conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (new,))
    applied.add(new)
    print(f"recognized previously applied {old} as {new}; expense data unchanged")


if __name__ == "__main__":
    try:
        run_migrations(os.environ["DATABASE_URL"])
    except psycopg.Error as exc:
        print(f"migration failed, rolled back: {exc}", file=sys.stderr)
        sys.exit(1)
