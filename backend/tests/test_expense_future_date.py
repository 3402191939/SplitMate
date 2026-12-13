from datetime import date

import pytest
import test_expense_create_api as creation_support

from app.expenses import dates

expense_group = creation_support.expense_group


def test_today_and_past_allowed_future_rejected(monkeypatch):
    monkeypatch.setattr(dates, "today_in_sydney", lambda: date(2026, 10, 14))
    assert dates.validate_expense_date("2026-10-13") == date(2026, 10, 13)
    assert dates.validate_expense_date("2026-10-14") == date(2026, 10, 14)
    with pytest.raises(ValueError, match="cannot be in the future"):
        dates.validate_expense_date("2026-10-15")


def test_future_create_and_edit_leave_database_unchanged(client, db_conn, expense_group):
    group, ids = expense_group
    headers = {"X-User-Id": str(ids[0])}
    body = {**creation_support.payload(ids), "expenseDate": "2024-02-29"}
    future = {**body, "expenseDate": "9999-12-31"}
    response = client.post(f"/groups/{group}/expenses", headers=headers, json=future)
    assert response.status_code == 422
    assert db_conn.execute("SELECT count(*) FROM expenses").fetchone()[0] == 0
    created = client.post(f"/groups/{group}/expenses", headers=headers, json=body)
    assert created.status_code == 201
    expense_id = created.json()["id"]
    before = client.get(f"/groups/{group}/expenses", headers=headers).json()
    response = client.put(f"/groups/{group}/expenses/{expense_id}", headers=headers, json=future)
    assert response.status_code == 422
    assert client.get(f"/groups/{group}/expenses", headers=headers).json() == before
