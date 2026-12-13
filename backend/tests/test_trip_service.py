from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.carpool.trip_models import UsageUpsert
from app.carpool.trip_service import InvalidTrip, validate_trip


def test_validate_trip_trims_description():
    assert validate_trip(date(2026, 10, 28), "  To the station  ") == "To the station"


def test_validate_trip_rejects_future_date():
    tomorrow_in_sydney = datetime.now(ZoneInfo("Australia/Sydney")).date() + timedelta(days=1)
    with pytest.raises(InvalidTrip):
        validate_trip(tomorrow_in_sydney, "To the station")


def test_validate_trip_rejects_blank_description():
    with pytest.raises(InvalidTrip):
        validate_trip(date(2026, 10, 28), "   ")


def test_validate_trip_rejects_description_over_1000_characters():
    with pytest.raises(InvalidTrip):
        validate_trip(date(2026, 10, 28), "x" * 1001)


def test_usage_payload_uses_location_ids():
    payload = UsageUpsert.model_validate({"pickupLocationId": 1, "dropoffLocationId": 4})
    assert payload.pickup_location_id == 1
    assert payload.dropoff_location_id == 4
