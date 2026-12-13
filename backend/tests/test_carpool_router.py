from datetime import date

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth import CurrentUser, get_current_user
from app.carpool import trip_router as carpool_module
from app.carpool import trip_service as service
from app.db import get_conn


def make_test_app() -> FastAPI:
    test_app = FastAPI()
    test_app.include_router(carpool_module.router)
    test_app.dependency_overrides[get_conn] = lambda: object()
    test_app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        id=1, name="Joy", email="joy@example.com"
    )
    return test_app


def test_create_trip_returns_created_id(monkeypatch):
    def fake_create_trip(conn, group_id, user_id, trip_date, description):
        assert (group_id, user_id) == (7, 1)
        assert trip_date == date(2026, 10, 28)
        assert description == "To the station"
        return {"id": 41}

    monkeypatch.setattr(service, "create_trip", fake_create_trip)
    with TestClient(make_test_app()) as client:
        response = client.post(
            "/groups/7/carpool/trips",
            json={"tripDate": "2026-10-28", "description": "  To the station  "},
        )

    assert response.status_code == 201
    assert response.json() == {"id": 41}


def test_create_trip_rejects_invalid_payload():
    with TestClient(make_test_app()) as client:
        response = client.post(
            "/groups/7/carpool/trips",
            json={"tripDate": "not-a-date", "description": "To the station"},
        )

    assert response.status_code == 422


def test_usage_endpoint_does_not_accept_client_distance(monkeypatch):
    def fake_usage(conn, group_id, trip_id, user_id, pickup_location_id, dropoff_location_id):
        assert (pickup_location_id, dropoff_location_id) == (1, 4)
        return {
            "user_id": 1,
            "user_name": "Joy",
            "pickup_location_id": 1,
            "dropoff_location_id": 4,
            "distance_meters": 10000,
        }

    monkeypatch.setattr(service, "upsert_usage", fake_usage)
    with TestClient(make_test_app()) as client:
        response = client.put(
            "/groups/7/carpool/trips/41/usage/me",
            json={"pickupLocationId": 1, "dropoffLocationId": 4, "distanceMeters": 1},
        )

    assert response.status_code == 200
    assert response.json()["distanceMeters"] == 10000


def test_locked_usage_update_returns_conflict(monkeypatch):
    def locked_usage(*args):
        raise service.TripLocked("Trip is locked")

    monkeypatch.setattr(service, "upsert_usage", locked_usage)
    with TestClient(make_test_app()) as client:
        response = client.put(
            "/groups/7/carpool/trips/41/usage/me",
            json={"pickupLocationId": 1, "dropoffLocationId": 4},
        )

    assert response.status_code == 409
    assert response.json() == {"detail": "Trip is locked"}


def test_deleting_missing_usage_returns_not_found(monkeypatch):
    def missing_usage(*args):
        raise service.TripNotFound("Trip or usage not found")

    monkeypatch.setattr(service, "delete_usage", missing_usage)
    with TestClient(make_test_app()) as client:
        response = client.delete("/groups/7/carpool/trips/41/usage/me")

    assert response.status_code == 404
    assert response.json() == {"detail": "Trip or usage not found"}


def test_deleting_trip_with_expenses_returns_conflict(monkeypatch):
    def locked_trip(*args):
        raise service.TripLocked("Trip has expenses")

    monkeypatch.setattr(service, "delete_trip", locked_trip)
    with TestClient(make_test_app()) as client:
        response = client.delete("/groups/7/carpool/trips/41")

    assert response.status_code == 409
    assert response.json() == {"detail": "Trip has expenses"}
