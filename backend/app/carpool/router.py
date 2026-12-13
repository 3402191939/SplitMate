from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import CurrentUser, get_current_user
from app.carpool import repository, service
from app.carpool.models import (
    EdgeRead,
    LocationRead,
    RouteCreate,
    RoutePreviewRead,
    RouteSavedRead,
)
from app.db import get_conn

router = APIRouter(
    prefix="/carpool",
    tags=["carpool"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/locations", response_model=list[LocationRead])
def get_locations(
    conn: psycopg.Connection = Depends(get_conn),
):
    return repository.list_locations(conn)


@router.get("/edges", response_model=list[EdgeRead])
def get_edges(
    conn: psycopg.Connection = Depends(get_conn),
):
    return repository.list_edges(conn)


@router.get("/route", response_model=RoutePreviewRead)
def get_route(
    start_id: Annotated[int, Query(alias="startId", gt=0)],
    end_id: Annotated[int, Query(alias="endId", gt=0)],
    conn: psycopg.Connection = Depends(get_conn),
):
    locations = repository.list_locations(conn)
    edges = repository.list_edges(conn)

    try:
        return service.plan_route(
            locations=locations,
            edges=edges,
            start_id=start_id,
            end_id=end_id,
        )
    except service.LocationNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc
    except (service.InvalidRoute, service.NoRouteFound) as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc


group_router = APIRouter(
    prefix="/groups",
    tags=["carpool"],
)


@group_router.post(
    "/{group_id}/carpool/routes",
    response_model=RouteSavedRead,
    status_code=201,
)
def create_route(
    group_id: int,
    payload: RouteCreate,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return service.save_route(
            conn=conn,
            group_id=group_id,
            user_id=user.id,
            start_id=payload.start_id,
            end_id=payload.end_id,
        )

    except service.GroupUnavailable as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except service.LocationNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except (service.InvalidRoute, service.NoRouteFound) as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
