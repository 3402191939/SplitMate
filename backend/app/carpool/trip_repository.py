from datetime import date

import psycopg
from psycopg.rows import dict_row


def create_trip(
    conn: psycopg.Connection,
    group_id: int,
    trip_date: date,
    description: str,
    user_id: int,
) -> dict:
    row = conn.execute(
        """INSERT INTO carpool_trips (group_id, trip_date, description, created_by)
           VALUES (%s, %s, %s, %s) RETURNING id""",
        (group_id, trip_date, description, user_id),
    ).fetchone()
    conn.commit()
    return {"id": row[0]}


def list_trips(conn: psycopg.Connection, group_id: int) -> list[dict]:
    with conn.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """SELECT id, group_id, trip_date, description, locked
               FROM carpool_trips WHERE group_id = %s
               ORDER BY trip_date DESC, id DESC""",
            (group_id,),
        )
        trips = cursor.fetchall()
    return [_add_passengers(conn, trip) for trip in trips]


def get_trip(conn: psycopg.Connection, group_id: int, trip_id: int) -> dict | None:
    with conn.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """SELECT id, group_id, trip_date, description, locked
               FROM carpool_trips WHERE id = %s AND group_id = %s""",
            (trip_id, group_id),
        )
        trip = cursor.fetchone()
    return _add_passengers(conn, trip) if trip else None


def _add_passengers(conn: psycopg.Connection, trip: dict) -> dict:
    with conn.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """SELECT p.user_id, u.name AS user_name,
                      p.pickup_location_id, p.dropoff_location_id, p.distance_meters
               FROM carpool_passenger_usage p JOIN users u ON u.id = p.user_id
               WHERE p.trip_id = %s ORDER BY p.user_id""",
            (trip["id"],),
        )
        trip["passengers"] = cursor.fetchall()
    return trip


def upsert_usage(
    conn, group_id: int, trip_id: int, user_id: int, pickup: int, dropoff: int, distance: int
) -> dict | None:
    with conn.transaction(), conn.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            "SELECT locked FROM carpool_trips WHERE id = %s AND group_id = %s FOR UPDATE",
            (trip_id, group_id),
        )
        trip = cursor.fetchone()
        if trip is None:
            return None
        if trip["locked"]:
            raise RuntimeError("Trip is locked")
        cursor.execute(
            """INSERT INTO carpool_passenger_usage
                   (trip_id, user_id, pickup_location_id, dropoff_location_id, distance_meters)
               VALUES (%s, %s, %s, %s, %s)
               ON CONFLICT (trip_id, user_id) DO UPDATE SET
                   pickup_location_id = EXCLUDED.pickup_location_id,
                   dropoff_location_id = EXCLUDED.dropoff_location_id,
                   distance_meters = EXCLUDED.distance_meters""",
            (trip_id, user_id, pickup, dropoff, distance),
        )
        cursor.execute("SELECT name FROM users WHERE id = %s", (user_id,))
        name = cursor.fetchone()["name"]
    conn.commit()
    return {
        "user_id": user_id,
        "user_name": name,
        "pickup_location_id": pickup,
        "dropoff_location_id": dropoff,
        "distance_meters": distance,
    }


def delete_usage(conn, group_id: int, trip_id: int, user_id: int) -> bool:
    with conn.transaction(), conn.cursor() as cursor:
        cursor.execute(
            "SELECT locked FROM carpool_trips WHERE id = %s AND group_id = %s FOR UPDATE",
            (trip_id, group_id),
        )
        trip = cursor.fetchone()
        if trip is None:
            return False
        if trip[0]:
            raise RuntimeError("Trip is locked")
        cursor.execute(
            "DELETE FROM carpool_passenger_usage WHERE trip_id = %s AND user_id = %s",
            (trip_id, user_id),
        )
        deleted = cursor.rowcount > 0
    conn.commit()
    return deleted


def delete_trip(conn: psycopg.Connection, group_id: int, trip_id: int) -> bool:
    with conn.transaction(), conn.cursor() as cursor:
        cursor.execute(
            "SELECT locked FROM carpool_trips WHERE id = %s AND group_id = %s FOR UPDATE",
            (trip_id, group_id),
        )
        trip = cursor.fetchone()
        if trip is None:
            return False
        if trip[0]:
            raise RuntimeError("Trip has expenses")
        cursor.execute("DELETE FROM carpool_trips WHERE id = %s", (trip_id,))
    conn.commit()
    return True
