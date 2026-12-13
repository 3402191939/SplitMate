"""Creation endpoint; expense history remains on its existing router."""

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import CurrentUser, get_current_user
from app.db import get_conn
from app.expenses.creation import (
    ExpenseCreate,
    GroupUnavailable,
    InvalidExpenseMembers,
    create_expense,
)

router = APIRouter(prefix="/groups", tags=["expenses"])


class CreatedExpense(BaseModel):
    id: int


@router.post("/{group_id}/expenses", status_code=201, response_model=CreatedExpense)
def record_expense(
    group_id: int,
    payload: ExpenseCreate,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return CreatedExpense(id=create_expense(conn, group_id, user.id, payload))
    except GroupUnavailable as exc:
        raise HTTPException(status_code=404, detail="Group not found") from exc
    except InvalidExpenseMembers as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Could not save expense. Try again.") from exc
