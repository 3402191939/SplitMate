import psycopg
from fastapi import APIRouter, Depends, HTTPException, Response

from app.auth import CurrentUser, get_current_user
from app.carpool import trip_service
from app.carpool.trip_models import (
    PassengerUsageRead,
    TripCreate,
    TripCreated,
    TripRead,
    UsageUpsert,
)
from app.db import get_conn

router = APIRouter(prefix="/groups/{group_id}/carpool", tags=["carpool trips"])


def _raise_http(error: ValueError):
    if isinstance(error, trip_service.TripForbidden | trip_service.TripNotFound):
        raise HTTPException(status_code=404, detail=str(error)) from error
    raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/trips", response_model=TripCreated, status_code=201)
def create_trip(
    group_id: int,
    payload: TripCreate,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return trip_service.create_trip(
            conn, group_id, user.id, payload.trip_date, payload.description
        )
    except ValueError as error:
        _raise_http(error)


@router.get("/trips", response_model=list[TripRead])
def list_trips(
    group_id: int,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return trip_service.list_trips(conn, group_id, user.id)
    except ValueError as error:
        _raise_http(error)


@router.get("/trips/{trip_id}", response_model=TripRead)
def get_trip(
    group_id: int,
    trip_id: int,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return trip_service.get_trip(conn, group_id, trip_id, user.id)
    except ValueError as error:
        _raise_http(error)


@router.put("/trips/{trip_id}/usage/me", response_model=PassengerUsageRead)
def put_usage(
    group_id: int,
    trip_id: int,
    payload: UsageUpsert,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return trip_service.upsert_usage(
            conn,
            group_id,
            trip_id,
            user.id,
            payload.pickup_location_id,
            payload.dropoff_location_id,
        )
    except trip_service.TripLocked as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except ValueError as error:
        _raise_http(error)


@router.delete("/trips/{trip_id}/usage/me", status_code=204)
def remove_usage(
    group_id: int,
    trip_id: int,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        trip_service.delete_usage(conn, group_id, trip_id, user.id)
    except trip_service.TripLocked as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except ValueError as error:
        _raise_http(error)
    return Response(status_code=204)


@router.delete("/trips/{trip_id}", status_code=204)
def remove_trip(
    group_id: int,
    trip_id: int,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        trip_service.delete_trip(conn, group_id, trip_id, user.id)
    except trip_service.TripLocked as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except ValueError as error:
        _raise_http(error)
    return Response(status_code=204)
