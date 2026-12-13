"""Expense updates use the shared integer-cent contract."""

from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Path, Response

from app.auth import CurrentUser, get_current_user
from app.db import get_conn
from app.expenses.deletion import ExpenseUnavailable
from app.expenses.editing import (
    CarpoolExpenseLocked,
    ExpenseUpdate,
    InvalidExpenseMembers,
    update_expense,
)

router = APIRouter(prefix="/groups", tags=["expenses"])


@router.put("/{group_id}/expenses/{expense_id}", status_code=204, response_class=Response)
def edit_expense(
    group_id: Annotated[int, Path(gt=0)],
    expense_id: Annotated[int, Path(gt=0)],
    payload: ExpenseUpdate,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
) -> Response:
    try:
        update_expense(conn, group_id, expense_id, user.id, payload)
    except ExpenseUnavailable as err:
        raise HTTPException(status_code=404, detail="Expense not found") from err
    except CarpoolExpenseLocked as err:
        raise HTTPException(status_code=409, detail=str(err)) from err
    except InvalidExpenseMembers as err:
        raise HTTPException(status_code=422, detail=str(err)) from err
    except psycopg.Error as err:
        raise HTTPException(
            status_code=503, detail="Update could not be confirmed. Reload or retry."
        ) from err
    return Response(status_code=204)
