import heapq

import psycopg

from app.carpool import repository
from app.carpool.models import (
    EdgeRead,
    LocationRead,
    RoutePreviewRead,
    RouteSavedRead,
    RouteStopRead,
)


class LocationNotFound(Exception):
    pass


class InvalidRoute(Exception):
    pass


class NoRouteFound(Exception):
    pass


def plan_route(
    locations: list[LocationRead],
    edges: list[EdgeRead],
    start_id: int,
    end_id: int,
) -> RoutePreviewRead:
    locations_by_id = {location.id: location for location in locations}

    if start_id not in locations_by_id or end_id not in locations_by_id:
        raise LocationNotFound("Start or end location does not exist")

    if start_id == end_id:
        raise InvalidRoute("Start and end locations must be different")

    graph: dict[int, list[tuple[int, int]]] = {location.id: [] for location in locations}

    for edge in edges:
        graph[edge.from_stop_id].append((edge.to_stop_id, edge.distance_meters))
        graph[edge.to_stop_id].append((edge.from_stop_id, edge.distance_meters))

    distances: dict[int, int] = {start_id: 0}

    previous: dict[int, tuple[int, int]] = {}

    queue: list[tuple[int, int]] = [(0, start_id)]

    while queue:
        current_distance, current_id = heapq.heappop(queue)

        if current_distance != distances.get(current_id):
            continue

        if current_id == end_id:
            break

        for neighbor_id, segment_distance in graph[current_id]:
            new_distance = current_distance + segment_distance

            old_distance = distances.get(neighbor_id)

            if old_distance is None or new_distance < old_distance:
                distances[neighbor_id] = new_distance
                previous[neighbor_id] = (
                    current_id,
                    segment_distance,
                )
                heapq.heappush(
                    queue,
                    (new_distance, neighbor_id),
                )

    if end_id not in distances:
        raise NoRouteFound("No route connects these locations")

    stop_ids = [end_id]
    reversed_segments: list[EdgeRead] = []
    current_id = end_id

    while current_id != start_id:
        previous_id, segment_distance = previous[current_id]

        reversed_segments.append(
            EdgeRead(
                from_stop_id=previous_id,
                to_stop_id=current_id,
                distance_meters=segment_distance,
            )
        )

        stop_ids.append(previous_id)
        current_id = previous_id

    stop_ids.reverse()
    reversed_segments.reverse()

    stops = [
        RouteStopRead(
            stop_id=stop_id,
            name=locations_by_id[stop_id].name,
            position=position,
        )
        for position, stop_id in enumerate(stop_ids)
    ]

    return RoutePreviewRead(
        stops=stops,
        segments=reversed_segments,
        total_distance_meters=distances[end_id],
    )


class GroupUnavailable(Exception):
    pass


def save_route(
    conn: psycopg.Connection,
    group_id: int,
    user_id: int,
    start_id: int,
    end_id: int,
) -> RouteSavedRead:
    try:
        with conn.transaction():
            if not repository.is_group_member(
                conn,
                group_id,
                user_id,
            ):
                raise GroupUnavailable("Group not found or you are not a member")

            locations = repository.list_locations(conn)
            edges = repository.list_edges(conn)

            route = plan_route(
                locations=locations,
                edges=edges,
                start_id=start_id,
                end_id=end_id,
            )

            route_id = repository.insert_route(
                conn=conn,
                group_id=group_id,
                user_id=user_id,
                route=route,
            )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    return RouteSavedRead(
        route_id=route_id,
        group_id=group_id,
        stops=route.stops,
        segments=route.segments,
        total_distance_meters=route.total_distance_meters,
    )
