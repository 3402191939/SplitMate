"""Custom-mode create/edit updates own usage and all trip shares atomically."""

import pytest

from app.carpool import entry


@pytest.fixture
def case(db_conn):
    users = [
        db_conn.execute(
            "INSERT INTO users (name, email) VALUES (%s, %s) RETURNING id",
            (name, name + "@entry.test"),
        ).fetchone()[0]
        for name in ("Joy", "Sam", "Outsider")
    ]
    group = db_conn.execute(
        "INSERT INTO groups (name, created_by) VALUES ('Entry group', %s) RETURNING id",
        (users[0],),
    ).fetchone()[0]
    for user in users[:2]:
        db_conn.execute(
            "INSERT INTO groupmembers (group_id, user_id) VALUES (%s, %s)", (group, user)
        )
    stops = [
        db_conn.execute(
            "INSERT INTO locations (name) VALUES (%s) ON CONFLICT (name) "
            "DO UPDATE SET name = EXCLUDED.name RETURNING id",
            (name,),
        ).fetchone()[0]
        for name in ("Entry A", "Entry B", "Entry C")
    ]
    for a, b, distance in [(stops[0], stops[1], 4000), (stops[1], stops[2], 6000)]:
        db_conn.execute(
            "INSERT INTO location_edges VALUES (%s, %s, %s) "
            "ON CONFLICT (location_a_id, location_b_id) DO UPDATE "
            "SET distance_m = EXCLUDED.distance_m",
            (min(a, b), max(a, b), distance),
        )
    db_conn.commit()
    return group, users, stops


def payload(case, **changes):
    _, users, stops = case
    return {
        "description": "Station pickup",
        "expenseDate": "2026-10-28",
        "amountCents": 1600,
        "payerId": users[0],
        "pickupLocationId": stops[0],
        "dropoffLocationId": stops[2],
        **changes,
    }


def url(case):
    return f"/groups/{case[0]}/carpool/entries"


def headers(case, user=0):
    return {"X-User-Id": str(case[1][user])}


def shares(db_conn, expense):
    return db_conn.execute(
        "SELECT user_id, share_cents FROM expense_splits WHERE expense_id = %s ORDER BY user_id",
        (expense,),
    ).fetchall()


def test_switch_user_edit_recalculates_one_expense_and_keeps_one_usage_per_person(
    client, db_conn, case
):
    created = client.post(url(case), headers=headers(case), json=payload(case))
    assert created.status_code == 201, created.text
    first, trip = created.json()["id"], created.json()["tripId"]
    assert shares(db_conn, first) == [(case[1][0], 1600)]
    # Sam joins the existing locked trip through its expense's Edit action.
    edited = client.put(
        f"{url(case)}/{first}",
        headers=headers(case, 1),
        json={"pickupLocationId": case[2][1], "dropoffLocationId": case[2][2]},
    )
    assert edited.status_code == 200, edited.text
    assert shares(db_conn, first) == [(case[1][0], 1000), (case[1][1], 600)]
    records = db_conn.execute(
        "SELECT user_id, pickup_location_id, distance_meters FROM carpool_passenger_usage "
        "WHERE trip_id = %s ORDER BY user_id",
        (trip,),
    ).fetchall()
    assert records == [(case[1][0], case[2][0], 10000), (case[1][1], case[2][1], 6000)]
    history = client.get(f"/groups/{case[0]}/expenses", headers=headers(case)).json()
    assert all(item["tripId"] == trip for item in history)
    credits = client.get(f"/groups/{case[0]}/carpool/credits", headers=headers(case)).json()
    assert [m["creditCents"] for m in credits["members"]] == [600, -600]
    # R2: both read APIs must reflect the shares recalculated by Sam's edit.
    response = client.get(f"/groups/{case[0]}/carpool/fairness-report", headers=headers(case))
    assert response.status_code == 200, response.text
    report = response.json()
    expected_money = [
        (case[1][0], 1600, 1000, 600),
        (case[1][1], 0, 600, -600),
    ]
    for members in (credits["members"], report["members"]):
        assert [
            (m["userId"], m["paidCents"], m["shareCents"], m["creditCents"]) for m in members
        ] == expected_money
        assert sum(m["shareCents"] for m in members) == 1600
        assert sum(m["creditCents"] for m in members) == 0
    assert report["tripCount"] == 1
    assert report["totalPaidCents"] == 1600
    assert report["totalDistanceMeters"] == 16000
    # Repeating Sam's edit replaces Sam's record; it cannot duplicate passengers.
    assert (
        client.put(
            f"{url(case)}/{first}",
            headers=headers(case, 1),
            json={"pickupLocationId": case[2][0], "dropoffLocationId": case[2][2]},
        ).status_code
        == 200
    )
    assert shares(db_conn, first) == [(case[1][0], 800), (case[1][1], 800)]
    assert db_conn.execute(
        "SELECT user_id, count(*), max(distance_meters) FROM carpool_passenger_usage "
        "WHERE trip_id = %s GROUP BY user_id ORDER BY user_id",
        (trip,),
    ).fetchall() == [(case[1][0], 1, 10000), (case[1][1], 1, 10000)]


@pytest.mark.parametrize("through_trip", [False, True])
def test_deleting_only_expense_removes_trip_and_passenger_records(
    client, db_conn, case, through_trip
):
    created = client.post(url(case), headers=headers(case), json=payload(case)).json()
    path = f"/groups/{case[0]}/expenses/{created['id']}"
    if through_trip:
        path = f"/groups/{case[0]}/carpool/trips/{created['tripId']}/expenses/" f"{created['id']}"
    response = client.delete(
        path,
        headers=headers(case),
    )
    assert response.status_code == 204
    assert db_conn.execute("SELECT count(*) FROM expenses").fetchone()[0] == 0
    assert db_conn.execute("SELECT count(*) FROM expense_splits").fetchone()[0] == 0
    assert db_conn.execute("SELECT count(*) FROM carpool_trip_expenses").fetchone()[0] == 0
    assert db_conn.execute("SELECT count(*) FROM carpool_passenger_usage").fetchone()[0] == 0
    assert db_conn.execute("SELECT count(*) FROM carpool_trips").fetchone()[0] == 0


def test_trip_delete_failure_rolls_back_expense_deletion(client, db_conn, case):
    import psycopg

    from app.db import get_conn
    from app.main import app

    created = client.post(url(case), headers=headers(case), json=payload(case)).json()

    class FailTripDelete:
        def __getattr__(self, name):
            return getattr(db_conn, name)

        def execute(self, sql, params=None):
            if sql.startswith("DELETE FROM carpool_trips"):
                raise psycopg.OperationalError("Simulated trip deletion failure")
            return db_conn.execute(sql, params)

    app.dependency_overrides[get_conn] = lambda: FailTripDelete()
    response = client.delete(f"/groups/{case[0]}/expenses/{created['id']}", headers=headers(case))
    assert response.status_code == 503
    assert shares(db_conn, created["id"]) == [(case[1][0], 1600)]
    for table in ["expenses", "carpool_trips", "carpool_passenger_usage", "carpool_trip_expenses"]:
        assert db_conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 1


def test_new_entry_failure_does_not_leave_trip_or_usage(client, db_conn, case):
    response = client.post(
        url(case), headers=headers(case), json=payload(case, dropoffLocationId=case[2][0])
    )
    assert response.status_code == 422
    assert db_conn.execute("SELECT count(*) FROM carpool_trips").fetchone()[0] == 0
    assert db_conn.execute("SELECT count(*) FROM expenses").fetchone()[0] == 0


def test_edit_rolls_back_all_expenses_and_usage_on_failure(client, db_conn, case, monkeypatch):
    created = client.post(url(case), headers=headers(case), json=payload(case)).json()
    first, trip = created["id"], created["tripId"]

    def fail(amount, usage):
        raise ValueError("Simulated calculation failure")

    monkeypatch.setattr(entry, "allocate_cents", fail)
    response = client.put(
        f"{url(case)}/{first}",
        headers=headers(case, 1),
        json={"pickupLocationId": case[2][1], "dropoffLocationId": case[2][2]},
    )
    assert response.status_code == 422
    assert shares(db_conn, first) == [(case[1][0], 1600)]
    assert db_conn.execute(
        "SELECT description, amount_cents FROM expenses WHERE id = %s", (first,)
    ).fetchone() == ("Station pickup", 1600)
    assert (
        db_conn.execute(
            "SELECT count(*) FROM carpool_passenger_usage WHERE trip_id = %s", (trip,)
        ).fetchone()[0]
        == 1
    )


def test_access_and_passenger_identity_are_enforced(client, db_conn, case):
    assert client.post(url(case), headers=headers(case, 2), json=payload(case)).status_code == 404
    assert (
        client.post(
            url(case), headers=headers(case), json=payload(case, userId=case[1][1])
        ).status_code
        == 422
    )
    first = client.post(url(case), headers=headers(case), json=payload(case)).json()
    usage = {"pickupLocationId": case[2][1], "dropoffLocationId": case[2][2]}
    assert (
        client.put(
            f"{url(case)}/{first['id'] + 999}", headers=headers(case), json=usage
        ).status_code
        == 404
    )
    assert (
        client.put(f"{url(case)}/{first['id']}", headers=headers(case, 2), json=usage).status_code
        == 404
    )
    for extra in [{"tripId": first["tripId"]}, {"amountCents": 10}, {"userId": case[1][1]}]:
        assert (
            client.put(
                f"{url(case)}/{first['id']}", headers=headers(case), json={**usage, **extra}
            ).status_code
            == 422
        )
    assert (
        client.post(
            url(case), headers=headers(case), json=payload(case, tripId=first["tripId"])
        ).status_code
        == 422
    )


def test_second_expense_for_same_trip_is_rejected(client, db_conn, case):
    created = client.post(url(case), headers=headers(case), json=payload(case)).json()
    response = client.post(
        f"/groups/{case[0]}/carpool/trips/{created['tripId']}/expenses",
        headers=headers(case),
        json={"description": "Duplicate", "amountCents": 100, "payerId": case[1][0]},
    )
    assert response.status_code == 422
    assert db_conn.execute("SELECT count(*) FROM expenses").fetchone()[0] == 1


def test_trip_uniqueness_is_enforced_in_database(client, db_conn, case):
    import psycopg

    created = client.post(url(case), headers=headers(case), json=payload(case)).json()
    with pytest.raises(psycopg.errors.UniqueViolation), db_conn.transaction():
        other = db_conn.execute(
            "INSERT INTO expenses (group_id, description, amount_cents, payer_id, created_by) "
            "VALUES (%s, 'Duplicate', 100, %s, %s) RETURNING id",
            (case[0], case[1][0], case[1][0]),
        ).fetchone()[0]
        db_conn.execute(
            "INSERT INTO carpool_trip_expenses (group_id, trip_id, expense_id) VALUES (%s, %s, %s)",
            (case[0], created["tripId"], other),
        )


@pytest.mark.parametrize(
    "amount",
    [
        pytest.param(-1, id="negative"),
        pytest.param(0, id="zero"),
        pytest.param(2147483648, id="above-maximum"),
        pytest.param(1.5, id="fractional-cent"),
    ],
)
def test_invalid_entry_amount_leaves_no_records(client, db_conn, case, amount):
    response = client.post(
        url(case),
        headers=headers(case),
        json=payload(case, amountCents=amount),
    )

    assert response.status_code == 422, response.text
    assert db_conn.execute("SELECT count(*) FROM carpool_trips").fetchone()[0] == 0
    assert db_conn.execute("SELECT count(*) FROM carpool_passenger_usage").fetchone()[0] == 0
    assert db_conn.execute("SELECT count(*) FROM expenses").fetchone()[0] == 0
    assert db_conn.execute("SELECT count(*) FROM carpool_trip_expenses").fetchone()[0] == 0
    assert db_conn.execute("SELECT count(*) FROM expense_splits").fetchone()[0] == 0
