"""Atomic Custom-mode expense entry and current-user passenger updates."""

from datetime import date

import psycopg
from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.auth import CurrentUser, get_current_user
from app.carpool import repository, service
from app.carpool.allocation import allocate_cents
from app.carpool.expense_models import TripExpenseCreate
from app.carpool.expense_router import raise_http
from app.carpool.expense_service import require_members, require_trip
from app.db import get_conn
from app.expenses.dates import validate_expense_date
from app.expenses.deletion import ExpenseUnavailable

router = APIRouter(prefix="/groups/{group_id}/carpool/entries", tags=["carpool entries"])


class CarpoolEntry(TripExpenseCreate):
    expenseDate: date
    pickupLocationId: int = Field(strict=True, gt=0)
    dropoffLocationId: int = Field(strict=True, gt=0)

    @field_validator("expenseDate", mode="before")
    @classmethod
    def valid_date(cls, value):
        return validate_expense_date(value)


class CarpoolUsageEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pickupLocationId: int = Field(strict=True, gt=0)
    dropoffLocationId: int = Field(strict=True, gt=0)


def replace_own_usage(conn, trip_id, user_id, payload):
    try:
        route = service.plan_route(
            repository.list_locations(conn),
            repository.list_edges(conn),
            payload.pickupLocationId,
            payload.dropoffLocationId,
        )
    except (service.LocationNotFound, service.InvalidRoute, service.NoRouteFound) as error:
        raise ValueError(str(error)) from error
    conn.execute(
        "INSERT INTO carpool_passenger_usage "
        "(trip_id, user_id, pickup_location_id, dropoff_location_id, distance_meters) "
        "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (trip_id, user_id) DO UPDATE SET "
        "pickup_location_id = EXCLUDED.pickup_location_id, "
        "dropoff_location_id = EXCLUDED.dropoff_location_id, "
        "distance_meters = EXCLUDED.distance_meters",
        (
            trip_id,
            user_id,
            payload.pickupLocationId,
            payload.dropoffLocationId,
            route.total_distance_meters,
        ),
    )


def replace_shares(conn, trip_id, expense_id, amount):
    usage = conn.execute(
        "SELECT user_id, distance_meters FROM carpool_passenger_usage "
        "WHERE trip_id = %s ORDER BY user_id",
        (trip_id,),
    ).fetchall()
    shares = allocate_cents(amount, usage)
    conn.execute("DELETE FROM expense_splits WHERE expense_id = %s", (expense_id,))
    for passenger_id, cents in shares.items():
        conn.execute(
            "INSERT INTO expense_splits (expense_id, user_id, share_cents) VALUES (%s, %s, %s)",
            (expense_id, passenger_id, cents),
        )


def save_entry(conn, group_id: int, user_id: int, payload: CarpoolEntry):
    try:
        with conn.transaction():
            require_members(conn, group_id, user_id)
            if payload.payerId != user_id:
                raise ValueError("The first passenger must be the payer of a new trip")
            trip_id = conn.execute(
                "INSERT INTO carpool_trips (group_id, trip_date, description, created_by) "
                "VALUES (%s, %s, %s, %s) RETURNING id",
                (group_id, payload.expenseDate, payload.description, user_id),
            ).fetchone()[0]
            replace_own_usage(conn, trip_id, user_id, payload)
            expense_id = conn.execute(
                "INSERT INTO expenses "
                "(group_id, description, amount_cents, payer_id, created_by, expense_date) "
                "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
                (
                    group_id,
                    payload.description,
                    payload.amountCents,
                    payload.payerId,
                    user_id,
                    payload.expenseDate,
                ),
            ).fetchone()[0]
            conn.execute(
                "INSERT INTO carpool_trip_expenses (group_id, trip_id, expense_id) "
                "VALUES (%s, %s, %s)",
                (group_id, trip_id, expense_id),
            )
            replace_shares(conn, trip_id, expense_id, payload.amountCents)
            conn.execute("UPDATE carpool_trips SET locked = TRUE WHERE id = %s", (trip_id,))
        conn.commit()
        return {"id": expense_id, "tripId": trip_id}
    except Exception:
        conn.rollback()
        raise


def edit_usage(conn, group_id, expense_id, user_id, payload):
    try:
        with conn.transaction():
            require_members(conn, group_id, user_id)
            link = conn.execute(
                "SELECT trip_id FROM carpool_trip_expenses WHERE group_id = %s AND expense_id = %s",
                (group_id, expense_id),
            ).fetchone()
            if link is None:
                raise ExpenseUnavailable
            trip_id = link[0]
            # Match expense deletion/creation lock order: group, trip, then expense.
            require_trip(conn, group_id, trip_id)
            expense = conn.execute(
                "SELECT amount_cents FROM expenses WHERE group_id = %s AND id = %s FOR UPDATE",
                (group_id, expense_id),
            ).fetchone()
            if expense is None:
                raise ExpenseUnavailable
            replace_own_usage(conn, trip_id, user_id, payload)
            replace_shares(conn, trip_id, expense_id, expense[0])
        conn.commit()
        return {"id": expense_id, "tripId": trip_id}
    except Exception:
        conn.rollback()
        raise


@router.post("", status_code=201)
def create_entry(
    group_id: int,
    payload: CarpoolEntry,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return save_entry(conn, group_id, user.id, payload)
    except (ExpenseUnavailable, ValueError, psycopg.Error) as error:
        raise_http(error)


@router.put("/{expense_id}")
def update_entry(
    group_id: int,
    expense_id: int,
    payload: CarpoolUsageEdit,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return edit_usage(conn, group_id, expense_id, user.id, payload)
    except (ExpenseUnavailable, ValueError, psycopg.Error) as error:
        raise_http(error)
