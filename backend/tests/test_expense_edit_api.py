"""Exercise actual database updates, authorization and transaction rollback."""

import os

import psycopg
import pytest
import test_expense_delete_api as deletion_test_support
from test_expense_delete_api import snapshot

from app.db import get_conn
from app.main import app

# Register the shared fixture without shadowing an imported name.
expense_data = deletion_test_support.expense_data


def payload(data):
    return {
        "description": " Updated dinner ",
        "amountCents": 1001,
        "payerId": data["member"],
        "splits": [
            {"userId": data["owner"], "shareCents": 501},
            {"userId": data["member"], "shareCents": 500},
        ],
    }


def update(client, data, body=None, user=None, group=None, expense=None):
    return client.put(
        f"/groups/{group or data['group']}/expenses/{expense or data['expense']}",
        headers={"X-User-Id": str(user or data["member"])},
        json=payload(data) if body is None else body,
    )


@pytest.mark.parametrize("actor", ["owner", "member"])
def test_update_committed_and_history_matches(client, db_conn, expense_data, actor):
    data = expense_data
    before = snapshot(db_conn)
    response = update(client, data, user=data[actor])
    assert response.status_code == 204
    assert response.content == b""
    with psycopg.connect(os.environ["TEST_DATABASE_URL"]) as verification:
        after = snapshot(verification)
        assert after[0][1:] == before[0][1:]
        row = verification.execute(
            "SELECT description, amount_cents, payer_id, created_by, created_at "
            "FROM expenses WHERE id = %s",
            (data["expense"],),
        ).fetchone()
        original = before[0][0]
        assert row[:4] == ("Updated dinner", 1001, data["member"], data["owner"])
        assert row[4] == original[6]
        assert verification.execute(
            "SELECT user_id, share_cents FROM expense_splits WHERE expense_id = %s "
            "ORDER BY user_id",
            (data["expense"],),
        ).fetchall() == [(data["owner"], 501), (data["member"], 500)]
    history = client.get(
        f"/groups/{data['group']}/expenses", headers={"X-User-Id": str(data["member"])}
    ).json()
    edited = next(item for item in history if item["id"] == data["expense"])
    assert edited["amountCents"] == 1001
    assert edited["payerId"] == data["member"]
    assert sum(split["shareCents"] for split in edited["splits"]) == 1001


@pytest.mark.parametrize("scenario", ["outsider", "wrong_group", "missing", "unknown"])
def test_reject_unauthorized_or_missing(client, db_conn, expense_data, scenario):
    data = expense_data
    before = snapshot(db_conn)
    kwargs = {
        "outsider": {"user": data["outsider"]},
        "wrong_group": {"group": data["other_group"], "user": data["owner"]},
        "missing": {"expense": 999999},
        "unknown": {"user": 999999},
    }[scenario]
    assert update(client, data, **kwargs).status_code == (401 if scenario == "unknown" else 404)
    assert snapshot(db_conn) == before


@pytest.mark.parametrize(
    "case",
    [
        "blank",
        "zero",
        "fraction",
        "bool",
        "overflow",
        "empty",
        "duplicate",
        "negative",
        "sum",
        "payer_outside",
        "split_outside",
        "extra",
    ],
)
def test_invalid_update_keeps_data(client, db_conn, expense_data, case):
    data = expense_data
    body = payload(data)
    if case == "blank":
        body["description"] = "  "
    elif case in ("zero", "fraction", "bool", "overflow"):
        body["amountCents"] = {"zero": 0, "fraction": 1.5, "bool": True, "overflow": 2147483648}[
            case
        ]
    elif case == "empty":
        body["splits"] = []
    elif case == "duplicate":
        body["splits"][1]["userId"] = data["owner"]
    elif case == "negative":
        body["splits"][0]["shareCents"] = -1
    elif case == "sum":
        body["splits"][0]["shareCents"] = 500
    elif case == "payer_outside":
        body["payerId"] = data["outsider"]
    elif case == "split_outside":
        body["splits"][0]["userId"] = data["outsider"]
    else:
        body["createdAt"] = "2020-01-01"
    before = snapshot(db_conn)
    assert update(client, data, body).status_code == 422
    assert snapshot(db_conn) == before


def test_replace_participants_and_zero_share(client, db_conn, expense_data):
    data = expense_data
    body = payload(data)
    body["splits"] = [{"userId": data["owner"], "shareCents": 1001}]
    assert update(client, data, body).status_code == 204
    assert db_conn.execute(
        "SELECT user_id FROM expense_splits WHERE expense_id = %s", (data["expense"],)
    ).fetchall() == [(data["owner"],)]
    body["splits"].append({"userId": data["member"], "shareCents": 0})
    assert update(client, data, body).status_code == 204
    assert update(client, data, body).status_code == 204


def test_failure_rolls_back_main_row_and_splits(client, db_conn, expense_data):
    data = expense_data
    before = snapshot(db_conn)
    db_conn.commit()

    class FailingConnection:
        def __getattr__(self, name):
            return getattr(db_conn, name)

        def commit(self):
            assert (
                db_conn.execute(
                    "SELECT amount_cents FROM expenses WHERE id = %s", (data["expense"],)
                ).fetchone()[0]
                == 1001
            )
            raise psycopg.OperationalError("Injected failure before commit")

    app.dependency_overrides[get_conn] = lambda: FailingConnection()
    try:
        assert update(client, data).status_code == 503
        assert snapshot(db_conn) == before
    finally:
        app.dependency_overrides[get_conn] = lambda: db_conn
    assert update(client, data).status_code == 204


def test_split_insert_failure_restores_previous_shares(client, db_conn, expense_data):
    before = snapshot(db_conn)
    db_conn.commit()

    class FailingInsert:
        def __getattr__(self, name):
            return getattr(db_conn, name)

        def execute(self, query, params=None):
            if query.startswith("INSERT INTO expense_splits"):
                raise psycopg.OperationalError("Injected split insert failure")
            return db_conn.execute(query, params)

    app.dependency_overrides[get_conn] = lambda: FailingInsert()
    try:
        assert update(client, expense_data).status_code == 503
        assert snapshot(db_conn) == before
    finally:
        app.dependency_overrides[get_conn] = lambda: db_conn
