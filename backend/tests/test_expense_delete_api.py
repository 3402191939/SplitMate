"""Real PostgreSQL tests; require shared group and expense migrations."""

import os

import psycopg
import pytest

from app.db import get_conn
from app.main import app


@pytest.fixture
def expense_data(db_conn):
    # Test-only data: does not depend on the unfinished Record Expense API.
    users = []
    for name in ("Owner", "Member", "Outsider"):
        users.append(
            db_conn.execute(
                "INSERT INTO users (name, email) VALUES (%s, %s) RETURNING id",
                (name, name.lower() + "@expense-test.example"),
            ).fetchone()[0]
        )
    owner, member, outsider = users
    group_ids = []
    for name in ("Delete tests A", "Delete tests B"):
        group_ids.append(
            db_conn.execute(
                "INSERT INTO groups (name, created_by) VALUES (%s, %s) RETURNING id",
                (name, owner),
            ).fetchone()[0]
        )
    group, other_group = group_ids
    for group_id, user_id in ((group, owner), (group, member), (other_group, owner)):
        db_conn.execute(
            "INSERT INTO groupmembers (group_id, user_id) VALUES (%s, %s)",
            (group_id, user_id),
        )
    expenses = []
    for group_id, amount in ((group, 1000), (group, 600), (other_group, 200)):
        expense_id = db_conn.execute(
            "INSERT INTO expenses (group_id, description, amount_cents, payer_id, created_by) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (group_id, "Sample", amount, owner, owner),
        ).fetchone()[0]
        expenses.append(expense_id)
        participants = (owner, member) if group_id == group else (owner,)
        for user_id in participants:
            db_conn.execute(
                "INSERT INTO expense_splits (expense_id, user_id, share_cents) VALUES (%s, %s, %s)",
                (expense_id, user_id, amount // len(participants)),
            )
    db_conn.commit()
    return dict(
        owner=owner,
        member=member,
        outsider=outsider,
        group=group,
        other_group=other_group,
        expense=expenses[0],
        remaining=expenses[1:],
    )


def snapshot(conn):
    return (
        conn.execute("SELECT * FROM expenses ORDER BY id").fetchall(),
        conn.execute("SELECT * FROM expense_splits ORDER BY expense_id, user_id").fetchall(),
    )


def delete(client, data, user=None, group=None, expense=None):
    group_id = data["group"] if group is None else group
    expense_id = data["expense"] if expense is None else expense
    return client.delete(
        f"/groups/{group_id}/expenses/{expense_id}",
        headers={"X-User-Id": str(data["owner"] if user is None else user)},
    )


@pytest.mark.parametrize("actor", ["owner", "member"])
def test_member_can_delete_persistently_with_cascading_splits(client, db_conn, expense_data, actor):
    data = expense_data
    response = delete(client, data, user=data[actor])
    assert response.status_code == 204
    assert response.content == b""
    # An independent connection proves the response followed a real COMMIT.
    with psycopg.connect(os.environ["TEST_DATABASE_URL"]) as verification:
        records, splits = snapshot(verification)
        assert [row[0] for row in records] == data["remaining"]
        assert all(row[0] != data["expense"] for row in splits)
        total = verification.execute(
            "SELECT SUM(amount_cents) FROM expenses WHERE group_id = %s", (data["group"],)
        ).fetchone()[0]
        assert total == 600
        # Derived net balances: paid minus shares. No stale contribution remains.
        for user_id, expected in ((data["owner"], 300), (data["member"], -300)):
            net = verification.execute(
                "SELECT (SELECT COALESCE(SUM(amount_cents), 0) FROM expenses "
                "WHERE group_id = %s AND payer_id = %s) - "
                "(SELECT COALESCE(SUM(s.share_cents), 0) FROM expense_splits s "
                "JOIN expenses e ON e.id = s.expense_id WHERE e.group_id = %s AND s.user_id = %s)",
                (data["group"], user_id, data["group"], user_id),
            ).fetchone()[0]
            assert net == expected


@pytest.mark.parametrize("scenario", ["outsider", "wrong_group", "missing", "unknown_user"])
def test_rejected_requests_leave_all_records_unchanged(client, db_conn, expense_data, scenario):
    data = expense_data
    before = snapshot(db_conn)
    kwargs = {
        "outsider": {"user": data["outsider"]},
        "wrong_group": {"group": data["other_group"]},
        "missing": {"expense": 999999},
        "unknown_user": {"user": 999999},
    }[scenario]
    response = delete(client, data, **kwargs)
    assert response.status_code == (401 if scenario == "unknown_user" else 404)
    assert snapshot(db_conn) == before


def test_repeat_delete_returns_404_without_deleting_other_records(client, db_conn, expense_data):
    assert delete(client, expense_data).status_code == 204
    before = snapshot(db_conn)
    assert delete(client, expense_data).status_code == 404
    assert snapshot(db_conn) == before


def test_commit_failure_rolls_back_expense_and_splits_and_allows_retry(
    client, db_conn, expense_data
):
    before = snapshot(db_conn)
    db_conn.commit()

    class FailingCommit:
        def __getattr__(self, name):
            return getattr(db_conn, name)

        def commit(self):
            # Auth starts the outer transaction; failure occurs after DELETE/cascade.
            assert (
                db_conn.execute(
                    "SELECT id FROM expenses WHERE id = %s", (expense_data["expense"],)
                ).fetchone()
                is None
            )
            assert (
                db_conn.execute(
                    "SELECT expense_id FROM expense_splits WHERE expense_id = %s",
                    (expense_data["expense"],),
                ).fetchone()
                is None
            )
            raise psycopg.OperationalError("Simulated pre-commit failure")

    app.dependency_overrides[get_conn] = lambda: FailingCommit()
    try:
        assert delete(client, expense_data).status_code == 503
        assert snapshot(db_conn) == before
    finally:
        app.dependency_overrides[get_conn] = lambda: db_conn
    assert delete(client, expense_data).status_code == 204


@pytest.mark.parametrize("group,expense", [(0, 1), (1, -1)])
def test_invalid_path_ids(client, expense_data, group, expense):
    assert delete(client, expense_data, group=group, expense=expense).status_code == 422
