import pytest

from app.carpool.models import EdgeRead, LocationRead
from app.carpool.service import InvalidRoute, LocationNotFound, NoRouteFound, plan_route

LOCATIONS = [LocationRead(id=index, name=name) for index, name in enumerate("ABCD", start=1)]
EDGES = [
    EdgeRead(from_stop_id=1, to_stop_id=2, distance_meters=4000),
    EdgeRead(from_stop_id=2, to_stop_id=3, distance_meters=2000),
    EdgeRead(from_stop_id=3, to_stop_id=4, distance_meters=4000),
]


def test_calculate_distance_for_example_route():
    assert plan_route(LOCATIONS, EDGES, 1, 4).total_distance_meters == 10000
    assert plan_route(LOCATIONS, EDGES, 2, 4).total_distance_meters == 6000
    assert plan_route(LOCATIONS, EDGES, 3, 4).total_distance_meters == 4000


def test_calculate_distance_rejects_same_or_reverse_stops():
    with pytest.raises(InvalidRoute):
        plan_route(LOCATIONS, EDGES, 1, 1)


def test_calculate_distance_rejects_stop_from_another_route():
    with pytest.raises(LocationNotFound):
        plan_route(LOCATIONS, EDGES, 1, 99)


def test_calculate_distance_rejects_missing_segment():
    with pytest.raises(NoRouteFound):
        plan_route(LOCATIONS, EDGES[:1], 1, 4)
