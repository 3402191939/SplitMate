"""Committed trip expenses, shared ledger compatibility and lifecycle checks."""

import os
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import psycopg
import pytest

from app.carpool import expense_service, trip_repository
from app.carpool.expense_models import TripExpenseCreate


@pytest.fixture
def carpool_case(db_conn):
    ids = [
        db_conn.execute(
            "INSERT INTO users (name, email) VALUES (%s, %s) RETURNING id",
            (name, name + "@carpool.test"),
        ).fetchone()[0]
        for name in ["Joy", "Sam", "Alex", "NonPassenger", "Outsider"]
    ]
    group = db_conn.execute(
        "INSERT INTO groups (name, created_by) VALUES (%s, %s) RETURNING id",
        ("Mileage tests", ids[0]),
    ).fetchone()[0]
    for user in ids[:4]:
        db_conn.execute(
            "INSERT INTO groupmembers (group_id, user_id) VALUES (%s, %s)", (group, user)
        )
    trip = db_conn.execute(
        "INSERT INTO carpool_trips (group_id, trip_date, description, created_by) "
        "VALUES (%s, %s, %s, %s) RETURNING id",
        (group, "2026-10-28", "Test trip", ids[0]),
    ).fetchone()[0]
    stops = [row[0] for row in db_conn.execute("SELECT id FROM locations ORDER BY id LIMIT 2")]
    for user, distance in zip(ids[:3], [10000, 6000, 4000], strict=True):
        db_conn.execute(
            "INSERT INTO carpool_passenger_usage "
            "(trip_id, user_id, pickup_location_id, dropoff_location_id, distance_meters) "
            "VALUES (%s, %s, %s, %s, %s)",
            (trip, user, *stops, distance),
        )
    db_conn.commit()
    return group, trip, ids, stops


def endpoint(case):
    return f"/groups/{case[0]}/carpool/trips/{case[1]}/expenses"


def headers(case, index=0):
    return {"X-User-Id": str(case[2][index])}


def body(case):
    return {"description": " Petrol ", "amountCents": 3000, "payerId": case[2][0]}


def create(client, case):
    response = client.post(endpoint(case), headers=headers(case), json=body(case))
    assert response.status_code == 201, response.text
    return response.json()["id"]


def locked(db_conn, case):
    return db_conn.execute("SELECT locked FROM carpool_trips WHERE id = %s", (case[1],)).fetchone()[
        0
    ]


def test_saved_shares_date_history_and_lifecycle(client, db_conn, carpool_case):
    case = carpool_case
    first = create(client, case)
    rows = client.get(endpoint(case), headers=headers(case, 1)).json()
    assert len(rows) == 1
    assert rows[0]["expenseDate"] == "2026-10-28"
    assert rows[0]["description"] == "Petrol"
    assert [s["shareCents"] for s in rows[0]["splits"]] == [1500, 900, 600]
    assert locked(db_conn, case)
    usage_url = f"/groups/{case[0]}/carpool/trips/{case[1]}/usage/me"
    assert (
        client.put(
            usage_url,
            headers=headers(case),
            json={
                "pickupLocationId": case[3][0],
                "dropoffLocationId": case[3][1],
            },
        ).status_code
        == 409
    )
    assert client.delete(usage_url, headers=headers(case)).status_code == 409
    assert (
        client.delete(
            f"/groups/{case[0]}/carpool/trips/{case[1]}", headers=headers(case)
        ).status_code
        == 409
    )
    ordinary = f"/groups/{case[0]}/expenses"
    assert len(client.get(ordinary, headers=headers(case)).json()) == 1
    update = {**body(case), "splits": [{"userId": case[2][0], "shareCents": 3000}]}
    assert client.put(f"{ordinary}/{first}", headers=headers(case), json=update).status_code == 409
    assert client.delete(f"{endpoint(case)}/{first}", headers=headers(case)).status_code == 204
    assert db_conn.execute("SELECT count(*) FROM carpool_trips").fetchone()[0] == 0
    assert db_conn.execute("SELECT count(*) FROM carpool_passenger_usage").fetchone()[0] == 0
    assert db_conn.execute("SELECT count(*) FROM carpool_trip_expenses").fetchone()[0] == 0
    assert db_conn.execute("SELECT count(*) FROM expense_splits").fetchone()[0] == 0
    assert client.delete(usage_url, headers=headers(case)).status_code == 404


@pytest.mark.parametrize(
    "changes",
    [
        {"amountCents": 0},
        {"amountCents": True},
        {"amountCents": 1.5},
        {"amountCents": 2147483648},
        {"description": "   "},
        {"description": "x" * 1001},
        {"splits": []},
        {"distanceMeters": 10},
        {"expenseDate": "2026-10-01"},
    ],
)
def test_rejects_invalid_payload_without_writes(client, db_conn, carpool_case, changes):
    case = carpool_case
    response = client.post(endpoint(case), headers=headers(case), json={**body(case), **changes})
    assert response.status_code == 422
    assert db_conn.execute("SELECT count(*) FROM expenses").fetchone()[0] == 0
    assert not locked(db_conn, case)


def test_permissions_and_wrong_trip(client, db_conn, carpool_case):
    case = carpool_case
    assert client.post(endpoint(case), headers=headers(case, 4), json=body(case)).status_code == 404
    assert client.get(endpoint(case), headers=headers(case, 4)).status_code == 404
    assert (
        client.post(
            endpoint(case),
            headers=headers(case),
            json={
                **body(case),
                "payerId": case[2][3],
            },
        ).status_code
        == 422
    )
    expense = create(client, case)
    wrong = f"/groups/{case[0]}/carpool/trips/{case[1] + 100}/expenses/{expense}"
    assert client.delete(wrong, headers=headers(case)).status_code == 404
    assert (
        client.get(
            endpoint(case).replace(f"/groups/{case[0]}/", "/groups/999999/"), headers=headers(case)
        ).status_code
        == 404
    )
    assert locked(db_conn, case)


def test_empty_trip_and_departed_passenger(client, db_conn, carpool_case):
    case = carpool_case
    db_conn.execute(
        "DELETE FROM groupmembers WHERE group_id = %s AND user_id = %s", (case[0], case[2][2])
    )
    db_conn.commit()
    assert client.post(endpoint(case), headers=headers(case), json=body(case)).status_code == 422
    db_conn.execute("DELETE FROM carpool_passenger_usage WHERE trip_id = %s", (case[1],))
    db_conn.commit()
    assert client.post(endpoint(case), headers=headers(case), json=body(case)).status_code == 422
    assert not locked(db_conn, case)


def test_link_failure_rolls_back_all_rows(client, db_conn, carpool_case, monkeypatch):
    def fail(*args):
        raise psycopg.IntegrityError("Injected association failure")

    monkeypatch.setattr(expense_service, "insert_link", fail)
    assert (
        client.post(
            endpoint(carpool_case), headers=headers(carpool_case), json=body(carpool_case)
        ).status_code
        == 503
    )
    for query in [
        "SELECT count(*) FROM expenses",
        "SELECT count(*) FROM expense_splits",
        "SELECT count(*) FROM carpool_trip_expenses",
    ]:
        assert db_conn.execute(query).fetchone()[0] == 0
    assert not locked(db_conn, carpool_case)


def test_group_delete_cascades(client, db_conn, carpool_case):
    create(client, carpool_case)
    db_conn.execute("DELETE FROM groups WHERE id = %s", (carpool_case[0],))
    db_conn.commit()
    assert db_conn.execute("SELECT count(*) FROM carpool_trip_expenses").fetchone()[0] == 0
    assert db_conn.execute("SELECT count(*) FROM expenses").fetchone()[0] == 0


def test_usage_waits_for_creation_and_then_sees_lock(db_conn, carpool_case, monkeypatch):
    case = carpool_case
    acquired, release, usage_started = Event(), Event(), Event()
    original = expense_service.insert_link
    usage_pids = []

    def pause(*args):
        original(*args)
        acquired.set()
        assert release.wait(10)

    monkeypatch.setattr(expense_service, "insert_link", pause)

    def create_worker():
        with psycopg.connect(os.environ["TEST_DATABASE_URL"]) as conn:
            conn.execute("SET statement_timeout = '8s'")
            return expense_service.create_trip_expense(
                conn, case[0], case[1], case[2][0], TripExpenseCreate(**body(case))
            )

    def usage_worker():
        with psycopg.connect(os.environ["TEST_DATABASE_URL"]) as conn:
            conn.execute("SET statement_timeout = '8s'")
            usage_pids.append(conn.info.backend_pid)
            usage_started.set()
            return trip_repository.upsert_usage(conn, case[0], case[1], case[2][0], *case[3], 9999)

    with ThreadPoolExecutor(max_workers=2) as pool:
        creation = pool.submit(create_worker)
        try:
            assert acquired.wait(10)
            usage = pool.submit(usage_worker)
            assert usage_started.wait(10)
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                waiting = db_conn.execute(
                    "SELECT cardinality(pg_blocking_pids(%s)) > 0", (usage_pids[0],)
                ).fetchone()[0]
                db_conn.commit()
                if waiting:
                    break
                time.sleep(0.01)
            else:
                pytest.fail("Usage mutation did not wait for the trip row lock")
        finally:
            release.set()
        assert creation.result(timeout=10) > 0
        with pytest.raises(RuntimeError, match="locked"):
            usage.result(timeout=10)
    assert (
        db_conn.execute(
            "SELECT distance_meters FROM carpool_passenger_usage "
            "WHERE trip_id = %s AND user_id = %s",
            (case[1], case[2][0]),
        ).fetchone()[0]
        == 10000
    )
