import psycopg

from app.carpool.models import (
    EdgeRead,
    LocationRead,
    RoutePreviewRead,
    RouteSavedRead,
    RouteStopRead,
)


def list_locations(conn: psycopg.Connection) -> list[LocationRead]:
    rows = conn.execute("SELECT id, name FROM locations ORDER BY id").fetchall()

    return [LocationRead(id=row[0], name=row[1]) for row in rows]


def list_edges(conn: psycopg.Connection) -> list[EdgeRead]:
    rows = conn.execute(
        """
        SELECT location_a_id, location_b_id, distance_m
        FROM location_edges
        ORDER BY location_a_id, location_b_id
        """
    ).fetchall()

    return [
        EdgeRead(
            from_stop_id=row[0],
            to_stop_id=row[1],
            distance_meters=row[2],
        )
        for row in rows
    ]


def is_group_member(
    conn: psycopg.Connection,
    group_id: int,
    user_id: int,
) -> bool:
    row = conn.execute(
        """
        SELECT id
        FROM groupmembers
        WHERE group_id = %s AND user_id = %s
        FOR SHARE
        """,
        (group_id, user_id),
    ).fetchone()

    return row is not None


def insert_route(
    conn: psycopg.Connection,
    group_id: int,
    user_id: int,
    route: RoutePreviewRead,
) -> int:
    row = conn.execute(
        """
        INSERT INTO carpool_routes (group_id, created_by)
        VALUES (%s, %s)
        RETURNING id
        """,
        (group_id, user_id),
    ).fetchone()

    route_id = row[0]

    for stop in route.stops:
        conn.execute(
            """
            INSERT INTO carpool_route_stops (
                route_id,
                position,
                location_id
            )
            VALUES (%s, %s, %s)
            """,
            (route_id, stop.position, stop.stop_id),
        )

    for position, segment in enumerate(route.segments):
        conn.execute(
            """
            INSERT INTO carpool_route_segments (
                route_id,
                from_position,
                to_position,
                distance_meters
            )
            VALUES (%s, %s, %s, %s)
            """,
            (
                route_id,
                position,
                position + 1,
                segment.distance_meters,
            ),
        )

    return route_id


def get_saved_route(
    conn: psycopg.Connection,
    group_id: int,
    route_id: int,
    user_id: int,
) -> RouteSavedRead | None:
    route = conn.execute(
        """
        SELECT r.id, r.group_id
        FROM carpool_routes AS r
        JOIN groupmembers AS gm
          ON gm.group_id = r.group_id
        WHERE r.id = %s
          AND r.group_id = %s
          AND gm.user_id = %s
        FOR SHARE OF r, gm
        """,
        (route_id, group_id, user_id),
    ).fetchone()

    if route is None:
        return None

    stop_rows = conn.execute(
        """
        SELECT s.location_id, l.name, s.position
        FROM carpool_route_stops AS s
        JOIN locations AS l ON l.id = s.location_id
        WHERE s.route_id = %s
        ORDER BY s.position
        """,
        (route_id,),
    ).fetchall()

    segment_rows = conn.execute(
        """
        SELECT
            start_stop.location_id,
            end_stop.location_id,
            segment.distance_meters
        FROM carpool_route_segments AS segment
        JOIN carpool_route_stops AS start_stop
          ON start_stop.route_id = segment.route_id
         AND start_stop.position = segment.from_position
        JOIN carpool_route_stops AS end_stop
          ON end_stop.route_id = segment.route_id
         AND end_stop.position = segment.to_position
        WHERE segment.route_id = %s
        ORDER BY segment.from_position
        """,
        (route_id,),
    ).fetchall()

    stops = [
        RouteStopRead(
            stop_id=row[0],
            name=row[1],
            position=row[2],
        )
        for row in stop_rows
    ]

    segments = [
        EdgeRead(
            from_stop_id=row[0],
            to_stop_id=row[1],
            distance_meters=row[2],
        )
        for row in segment_rows
    ]

    return RouteSavedRead(
        route_id=route[0],
        group_id=route[1],
        stops=stops,
        segments=segments,
        total_distance_meters=sum(segment.distance_meters for segment in segments),
    )
