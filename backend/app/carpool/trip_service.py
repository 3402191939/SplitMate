from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.carpool import repository, service, trip_repository


class TripNotFound(ValueError):
    pass


class TripForbidden(ValueError):
    pass


class InvalidTrip(ValueError):
    pass


class TripLocked(ValueError):
    pass


def validate_trip(trip_date: date, description: str) -> str:
    if trip_date > datetime.now(ZoneInfo("Australia/Sydney")).date():
        raise InvalidTrip("Trip date cannot be in the future")
    clean_description = description.strip()
    if not 1 <= len(clean_description) <= 1000:
        raise InvalidTrip("Description must be between 1 and 1000 characters")
    return clean_description


def require_member(conn, group_id: int, user_id: int) -> None:
    if not repository.is_group_member(conn, group_id, user_id):
        raise TripForbidden("Group not found")


def create_trip(conn, group_id: int, user_id: int, trip_date: date, description: str):
    require_member(conn, group_id, user_id)
    return trip_repository.create_trip(
        conn, group_id, trip_date, validate_trip(trip_date, description), user_id
    )


def list_trips(conn, group_id: int, user_id: int):
    require_member(conn, group_id, user_id)
    return trip_repository.list_trips(conn, group_id)


def get_trip(conn, group_id: int, trip_id: int, user_id: int):
    require_member(conn, group_id, user_id)
    trip = trip_repository.get_trip(conn, group_id, trip_id)
    if trip is None:
        raise TripNotFound("Trip not found")
    return trip


def upsert_usage(conn, group_id: int, trip_id: int, user_id: int, pickup: int, dropoff: int):
    require_member(conn, group_id, user_id)
    try:
        route = service.plan_route(
            repository.list_locations(conn), repository.list_edges(conn), pickup, dropoff
        )
        result = trip_repository.upsert_usage(
            conn, group_id, trip_id, user_id, pickup, dropoff, route.total_distance_meters
        )
    except RuntimeError as error:
        raise TripLocked(str(error)) from error
    except ValueError as error:
        raise InvalidTrip(str(error)) from error
    if result is None:
        raise TripNotFound("Trip not found")
    return result


def delete_usage(conn, group_id: int, trip_id: int, user_id: int):
    require_member(conn, group_id, user_id)
    try:
        deleted = trip_repository.delete_usage(conn, group_id, trip_id, user_id)
    except RuntimeError as error:
        raise TripLocked(str(error)) from error
    if not deleted:
        raise TripNotFound("Trip or usage not found")


def delete_trip(conn, group_id: int, trip_id: int, user_id: int):
    require_member(conn, group_id, user_id)
    try:
        deleted = trip_repository.delete_trip(conn, group_id, trip_id)
    except RuntimeError as error:
        raise TripLocked(str(error)) from error
    if not deleted:
        raise TripNotFound("Trip not found")
