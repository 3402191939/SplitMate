"""Record expenses through HTTP and verify committed rows and history."""

import pytest


@pytest.fixture
def expense_group(db_conn):
    ids = []
    for name in ["Owner", "Member", "Outsider"]:
        ids.append(
            db_conn.execute(
                "INSERT INTO users (name, email) VALUES (%s, %s) RETURNING id",
                (name, name + "@example.com"),
            ).fetchone()[0]
        )
    group = db_conn.execute(
        "INSERT INTO groups (name, created_by) VALUES (%s, %s) RETURNING id",
        ("Record test", ids[0]),
    ).fetchone()[0]
    for user in ids[:2]:
        db_conn.execute(
            "INSERT INTO groupmembers (group_id, user_id) VALUES (%s, %s)", (group, user)
        )
    db_conn.commit()
    return group, ids


def payload(ids):
    return {
        "description": " Dinner ",
        "amountCents": 1001,
        "payerId": ids[0],
        "splits": [{"userId": ids[0], "shareCents": 501}, {"userId": ids[1], "shareCents": 500}],
    }


def test_create_commits_and_all_members_read_history(client, db_conn, expense_group):
    group, ids = expense_group
    response = client.post(
        f"/groups/{group}/expenses", json=payload(ids), headers={"X-User-Id": str(ids[1])}
    )
    assert response.status_code == 201
    expense = response.json()["id"]
    assert db_conn.execute(
        "SELECT description, amount_cents, payer_id, created_by FROM expenses WHERE id = %s",
        (expense,),
    ).fetchone() == ("Dinner", 1001, ids[0], ids[1])
    db_conn.rollback()  # Reading must not be the transaction that saved the expense.
    for user in ids[:2]:
        history = client.get(f"/groups/{group}/expenses", headers={"X-User-Id": str(user)})
        assert history.status_code == 200
        row = history.json()[0]
        assert row["id"] == expense
        assert row["payerName"] == "Owner"
        assert sum(split["shareCents"] for split in row["splits"]) == 1001


@pytest.mark.parametrize(
    "case",
    [
        "sum",
        "duplicate",
        "negative",
        "float",
        "bool",
        "zero",
        "blank",
        "empty",
        "outside",
        "payer",
        "extra",
    ],
)
def test_invalid_creation_has_no_writes(client, db_conn, expense_group, case):
    group, ids = expense_group
    body = payload(ids)
    if case == "sum":
        body["splits"][0]["shareCents"] = 500
    elif case == "duplicate":
        body["splits"][1]["userId"] = ids[0]
    elif case in ["negative", "float", "bool", "zero"]:
        body["amountCents"] = {"negative": -1, "float": 10.01, "bool": True, "zero": 0}[case]
    elif case == "blank":
        body["description"] = "   "
    elif case == "empty":
        body["splits"] = []
    elif case == "outside":
        body["splits"][1]["userId"] = ids[2]
    elif case == "payer":
        body["payerId"] = ids[2]
    else:
        body["created_by"] = ids[2]
    response = client.post(
        f"/groups/{group}/expenses", json=body, headers={"X-User-Id": str(ids[0])}
    )
    assert response.status_code == 422
    assert db_conn.execute("SELECT count(*) FROM expenses").fetchone()[0] == 0


@pytest.mark.parametrize("missing", [False, True])
def test_unavailable_group_is_hidden(client, db_conn, expense_group, missing):
    group, ids = expense_group
    response = client.post(
        f"/groups/{group + 999 if missing else group}/expenses",
        json=payload(ids),
        headers={"X-User-Id": str(ids[2])},
    )
    assert response.status_code == 404
    assert db_conn.execute("SELECT count(*) FROM expenses").fetchone()[0] == 0


def test_zero_share_allowed(client, expense_group):
    group, ids = expense_group
    body = payload(ids)
    body["splits"][0]["shareCents"] = 1001
    body["splits"][1]["shareCents"] = 0
    assert (
        client.post(
            f"/groups/{group}/expenses", json=body, headers={"X-User-Id": str(ids[0])}
        ).status_code
        == 201
    )


def test_split_failure_rolls_back_expense(client, db_conn, expense_group):
    group, ids = expense_group
    db_conn.execute(
        "ALTER TABLE expense_splits ADD CONSTRAINT test_reject_share " "CHECK (share_cents <> 500)"
    )
    db_conn.commit()
    try:
        response = client.post(
            f"/groups/{group}/expenses", json=payload(ids), headers={"X-User-Id": str(ids[0])}
        )
        assert response.status_code == 503
        assert db_conn.execute("SELECT count(*) FROM expenses").fetchone()[0] == 0
        assert db_conn.execute("SELECT count(*) FROM expense_splits").fetchone()[0] == 0
    finally:
        db_conn.rollback()
        db_conn.execute("ALTER TABLE expense_splits DROP CONSTRAINT test_reject_share")
        db_conn.commit()
