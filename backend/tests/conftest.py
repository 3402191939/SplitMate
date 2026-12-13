import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.db import get_conn
from app.main import app
from scripts.migrate import run_migrations

TEST_DATABASE_URL = os.environ["TEST_DATABASE_URL"]


@pytest.fixture(scope="session", autouse=True)
def migrated_test_database():
    run_migrations(TEST_DATABASE_URL)


@pytest.fixture
def db_conn():
    """A connection to the test database, with users/notes cleared first.

    Truncating before each test (rather than wrapping the test in a
    transaction) keeps this fixture simple: the app under test uses this
    same connection, commits and all, exactly as it would against the real
    database.
    """
    conn = psycopg.connect(TEST_DATABASE_URL)
    conn.execute("TRUNCATE notes, users RESTART IDENTITY CASCADE")
    conn.commit()
    yield conn
    conn.close()


@pytest.fixture
def client(db_conn):
    app.dependency_overrides[get_conn] = lambda: db_conn
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def seeded_user(db_conn) -> int:
    row = db_conn.execute(
        "INSERT INTO users (name, email) VALUES (%s, %s) RETURNING id",
        ("Test User", "test.user@example.com"),
    ).fetchone()
    db_conn.commit()
    return row[0]
