"""Credits conserve money across trips and exclude the ordinary expense ledger."""

import pytest
from test_carpool_expenses_api import carpool_case as make_case
from test_carpool_expenses_api import create, headers


@pytest.fixture
def credit_case(db_conn):
    return make_case.__wrapped__(db_conn)


def credits(client, case):
    response = client.get(f"/groups/{case[0]}/carpool/credits", headers=headers(case))
    assert response.status_code == 200, response.text
    assert response.json()["groupId"] == case[0]
    return response.json()["members"]


def test_cumulative_credits_and_delete(client, db_conn, credit_case):
    case = credit_case
    first = create(client, case)
    group, _, ids, stops = case
    trip = db_conn.execute(
        "INSERT INTO carpool_trips (group_id, trip_date, description, created_by) "
        "VALUES (%s, '2026-10-29', 'Return', %s) RETURNING id",
        (group, ids[0]),
    ).fetchone()[0]
    for user, distance in zip(ids[:2], [10000, 6000], strict=True):
        db_conn.execute(
            "INSERT INTO carpool_passenger_usage "
            "(trip_id, user_id, pickup_location_id, dropoff_location_id, distance_meters) "
            "VALUES (%s, %s, %s, %s, %s)",
            (trip, user, *stops, distance),
        )
    db_conn.commit()
    result = client.post(
        f"/groups/{group}/carpool/trips/{trip}/expenses",
        headers=headers(case),
        json={"description": "Return petrol", "amountCents": 3200, "payerId": ids[1]},
    )
    assert result.status_code == 201
    rows = credits(client, case)
    assert [r["creditCents"] for r in rows] == [-500, 1100, -600, 0]
    assert [r["paidCents"] for r in rows] == [3000, 3200, 0, 0]
    assert [r["shareCents"] for r in rows] == [3500, 2100, 600, 0]
    assert sum(r["creditCents"] for r in rows) == 0
    assert [r["userId"] for r in rows] == ids[:4]
    # An ordinary expense must not affect carpool credit.
    db_conn.execute(
        "INSERT INTO expenses (group_id, description, amount_cents, payer_id, created_by, "
        "expense_date) VALUES (%s, 'Lunch', 999, %s, %s, '2026-10-29')",
        (group, ids[0], ids[0]),
    )
    db_conn.commit()
    assert credits(client, case) == rows
    # A former passenger's historical debt must not disappear.
    db_conn.execute(
        "DELETE FROM groupmembers WHERE group_id = %s AND user_id = %s", (group, ids[2])
    )
    db_conn.commit()
    assert credits(client, case) == rows
    assert (
        client.delete(f"/groups/{group}/expenses/{first}", headers=headers(case)).status_code == 204
    )
    assert [r["creditCents"] for r in credits(client, case)] == [-2000, 2000, 0]
    assert (
        client.delete(
            f"/groups/{group}/carpool/trips/{trip}/expenses/{result.json()['id']}",
            headers=headers(case),
        ).status_code
        == 204
    )
    assert all(
        r["creditCents"] == r["paidCents"] == r["shareCents"] == 0 for r in credits(client, case)
    )


def test_credit_permissions_and_empty_ledger(client, credit_case):
    case = credit_case
    assert len(credits(client, case)) == 4
    assert all(
        row["paidCents"] == row["shareCents"] == row["creditCents"] == 0
        for row in credits(client, case)
    )
    url = f"/groups/{case[0]}/carpool/credits"
    assert client.get(url, headers=headers(case, 4)).status_code == 404
    assert client.get("/groups/999999/carpool/credits", headers=headers(case)).status_code == 404
