from datetime import UTC, date, datetime
from pathlib import Path

import pytest
import test_expense_create_api as creation_support

expense_group = creation_support.expense_group


def test_expense_dates_round_trip_and_sort_without_changing_creation_time(
    client, db_conn, expense_group
):
    group, ids = expense_group
    headers = {"X-User-Id": str(ids[0])}
    body = {**creation_support.payload(ids), "expenseDate": "2024-02-29"}
    first = client.post(f"/groups/{group}/expenses", headers=headers, json=body)
    assert first.status_code == 201
    expense_id = first.json()["id"]
    created_at = db_conn.execute(
        "SELECT created_at FROM expenses WHERE id = %s", (expense_id,)
    ).fetchone()[0]
    second = client.post(
        f"/groups/{group}/expenses", headers=headers, json={**body, "expenseDate": "2023-01-01"}
    )
    assert second.status_code == 201
    history = client.get(f"/groups/{group}/expenses", headers=headers).json()
    assert [item["expenseDate"] for item in history] == ["2024-02-29", "2023-01-01"]
    changed = client.put(
        f"/groups/{group}/expenses/{expense_id}",
        headers=headers,
        json={**body, "expenseDate": "2022-12-31"},
    )
    assert changed.status_code == 204
    # Older clients omitting the field must preserve the recorded date.
    unchanged = client.put(
        f"/groups/{group}/expenses/{expense_id}",
        headers=headers,
        json=creation_support.payload(ids),
    )
    assert unchanged.status_code == 204
    assert db_conn.execute(
        "SELECT expense_date, created_at FROM expenses WHERE id = %s", (expense_id,)
    ).fetchone() == (date(2022, 12, 31), created_at)
    assert (
        client.get(f"/groups/{group}/expenses", headers=headers).json()[0]["id"]
        == second.json()["id"]
    )


@pytest.mark.parametrize(
    "value", ["2025-02-29", "2026-13-01", "2026-01-01T00:00:00Z", "", None, 123]
)
def test_invalid_dates_rejected_without_writes(client, db_conn, expense_group, value):
    group, ids = expense_group
    headers = {"X-User-Id": str(ids[0])}
    body = creation_support.payload(ids)
    response = client.post(
        f"/groups/{group}/expenses", headers=headers, json={**body, "expenseDate": value}
    )
    assert response.status_code == 422
    assert db_conn.execute("SELECT count(*) FROM expenses").fetchone()[0] == 0
    good = client.post(
        f"/groups/{group}/expenses", headers=headers, json={**body, "expenseDate": "2024-02-29"}
    )
    expense_id = good.json()["id"]
    response = client.put(
        f"/groups/{group}/expenses/{expense_id}",
        headers=headers,
        json={**body, "expenseDate": value},
    )
    assert response.status_code == 422
    assert db_conn.execute(
        "SELECT expense_date FROM expenses WHERE id = %s", (expense_id,)
    ).fetchone()[0] == date(2024, 2, 29)


def test_migration_backfills_sydney_day_and_preserves_timestamp(db_conn):
    # A temporary table shadows the real table; this tests legacy rows safely.
    db_conn.execute(
        "CREATE TEMP TABLE expenses (id integer, group_id integer, created_at timestamptz)"
    )
    original = datetime(2026, 10, 13, 23, 30, tzinfo=UTC)
    db_conn.execute("INSERT INTO expenses VALUES (%s, %s, %s)", (1, 7, original))
    migration = Path(__file__).resolve().parents[1] / "migrations" / "0007_add_expense_date.sql"
    db_conn.execute(migration.read_text())
    assert db_conn.execute("SELECT expense_date, created_at FROM expenses").fetchone() == (
        date(2026, 10, 14),
        original,
    )
    db_conn.rollback()
