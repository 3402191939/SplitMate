"""Report totals, inclusive dates, group isolation and ledger changes."""

import pytest
from test_carpool_expenses_api import carpool_case as make_case
from test_carpool_expenses_api import create, headers


@pytest.fixture
def report_case(client, db_conn):
    case = make_case.__wrapped__(db_conn)
    first = create(client, case)
    group, _, users, stops = case
    trip = db_conn.execute(
        "INSERT INTO carpool_trips (group_id, trip_date, description, created_by) "
        "VALUES (%s, '2026-10-29', 'Return', %s) RETURNING id",
        (group, users[0]),
    ).fetchone()[0]
    for user, metres in zip(users[:2], [10000, 6000], strict=True):
        db_conn.execute(
            "INSERT INTO carpool_passenger_usage "
            "(trip_id, user_id, pickup_location_id, dropoff_location_id, distance_meters) "
            "VALUES (%s, %s, %s, %s, %s)",
            (trip, user, *stops, metres),
        )
    # Ordinary expenses must not enter the carpool report.
    ordinary = db_conn.execute(
        "INSERT INTO expenses (group_id, description, amount_cents, payer_id, created_by) "
        "VALUES (%s, 'Lunch', 777, %s, %s) RETURNING id",
        (group, users[0], users[0]),
    ).fetchone()[0]
    db_conn.execute("INSERT INTO expense_splits VALUES (%s, %s, 777)", (ordinary, users[0]))
    db_conn.commit()
    response = client.post(
        f"/groups/{group}/carpool/trips/{trip}/expenses",
        headers=headers(case),
        json={"description": "Return petrol", "amountCents": 3200, "payerId": users[1]},
    )
    assert response.status_code == 201
    return case, first


def report(client, case, **params):
    response = client.get(
        f"/groups/{case[0]}/carpool/fairness-report", headers=headers(case), params=params
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_report_does_not_multiply_usage_or_payments(client, report_case):
    case, _ = report_case
    data = report(client, case)
    assert data["tripCount"] == 2
    assert data["totalDistanceMeters"] == 36000
    assert data["totalPaidCents"] == 6200
    assert data["startDate"] is data["endDate"] is None
    rows = data["members"]
    assert [r["tripCount"] for r in rows] == [2, 2, 1, 0]
    assert [r["distanceMeters"] for r in rows] == [20000, 12000, 4000, 0]
    assert [r["paidCents"] for r in rows] == [3000, 3200, 0, 0]
    assert [r["shareCents"] for r in rows] == [3500, 2100, 600, 0]
    assert [r["creditCents"] for r in rows] == [-500, 1100, -600, 0]
    assert sum(r["creditCents"] for r in rows) == 0


@pytest.mark.parametrize(
    "params,trips,metres,cents",
    [
        ({"startDate": "2026-10-28", "endDate": "2026-10-28"}, 1, 20000, 3000),
        ({"startDate": "2026-10-29"}, 1, 16000, 3200),
        ({"endDate": "2026-10-28"}, 1, 20000, 3000),
        ({"startDate": "2026-10-28", "endDate": "2026-10-29"}, 2, 36000, 6200),
        ({"endDate": "2026-10-27"}, 0, 0, 0),
    ],
)
def test_inclusive_and_open_date_ranges(client, report_case, params, trips, metres, cents):
    case, _ = report_case
    data = report(client, case, **params)
    assert (data["tripCount"], data["totalDistanceMeters"], data["totalPaidCents"]) == (
        trips,
        metres,
        cents,
    )
    assert sum(m["shareCents"] for m in data["members"]) == cents


def test_permissions_invalid_dates_and_group_isolation(client, db_conn, report_case):
    case, _ = report_case
    url = f"/groups/{case[0]}/carpool/fairness-report"
    assert client.get(url, headers=headers(case, 4)).status_code == 404
    assert (
        client.get("/groups/999999/carpool/fairness-report", headers=headers(case)).status_code
        == 404
    )
    for params in [
        {"startDate": "bad"},
        {"endDate": "2026-02-30"},
        {"startDate": "2026-10-30", "endDate": "2026-10-01"},
    ]:
        assert client.get(url, headers=headers(case), params=params).status_code == 422
    other = db_conn.execute(
        "INSERT INTO groups (name, created_by) VALUES ('Other', %s) RETURNING id",
        (case[2][0],),
    ).fetchone()[0]
    db_conn.execute(
        "INSERT INTO groupmembers (group_id, user_id) VALUES (%s, %s)", (other, case[2][0])
    )
    db_conn.commit()
    data = report(client, (other, *case[1:]))
    assert data["groupId"] == other
    assert data["tripCount"] == data["totalPaidCents"] == data["totalDistanceMeters"] == 0
    assert len(data["members"]) == 1


def test_former_members_and_deletion_use_saved_data(client, db_conn, report_case):
    case, first = report_case
    db_conn.execute(
        "DELETE FROM groupmembers WHERE group_id = %s AND user_id = %s", (case[0], case[2][2])
    )
    db_conn.commit()
    data = report(client, case)
    former = next(m for m in data["members"] if m["userId"] == case[2][2])
    assert not former["isCurrentMember"]
    assert former["shareCents"] == 600
    assert (
        client.delete(f"/groups/{case[0]}/expenses/{first}", headers=headers(case)).status_code
        == 204
    )
    data = report(client, case)
    assert data["tripCount"] == 1
    assert data["totalDistanceMeters"] == 16000
    assert data["totalPaidCents"] == 3200
    assert sum(m["shareCents"] for m in data["members"]) == 3200
