"""Create, list and delete mileage-based expenses within a group trip."""

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Response

from app.auth import CurrentUser, get_current_user
from app.carpool import expense_service
from app.carpool.expense_models import TripExpenseCreate
from app.db import get_conn
from app.expenses.deletion import ExpenseUnavailable

router = APIRouter(
    prefix="/groups/{group_id}/carpool/trips/{trip_id}/expenses", tags=["carpool expenses"]
)


def raise_http(error: Exception):
    if isinstance(error, ExpenseUnavailable):
        raise HTTPException(status_code=404, detail="Trip or expense not found") from error
    if isinstance(error, ValueError):
        raise HTTPException(status_code=422, detail=str(error)) from error
    raise HTTPException(
        status_code=503, detail="Operation could not be confirmed. Refresh before trying again."
    ) from error


@router.post("", status_code=201)
def create_expense(
    group_id: int,
    trip_id: int,
    payload: TripExpenseCreate,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return {
            "id": expense_service.create_trip_expense(conn, group_id, trip_id, user.id, payload)
        }
    except (ExpenseUnavailable, ValueError, psycopg.Error) as error:
        raise_http(error)


@router.get("")
def list_expenses(
    group_id: int,
    trip_id: int,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return expense_service.list_trip_expenses(conn, group_id, trip_id, user.id)
    except (ExpenseUnavailable, psycopg.Error) as error:
        raise_http(error)


@router.delete("/{expense_id}", status_code=204)
def remove_expense(
    group_id: int,
    trip_id: int,
    expense_id: int,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        expense_service.delete_trip_expense(conn, group_id, trip_id, expense_id, user.id)
    except (ExpenseUnavailable, psycopg.Error) as error:
        raise_http(error)
    return Response(status_code=204)
