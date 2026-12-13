"""Separate router so the history team's GET implementation is not overwritten."""

from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Path, Response

from app.auth import CurrentUser, get_current_user
from app.db import get_conn
from app.expenses.deletion import ExpenseUnavailable, delete_expense

router = APIRouter(prefix="/groups", tags=["expenses"])


@router.delete("/{group_id}/expenses/{expense_id}", status_code=204, response_class=Response)
def remove_expense(
    group_id: Annotated[int, Path(gt=0)],
    expense_id: Annotated[int, Path(gt=0)],
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
) -> Response:
    try:
        delete_expense(conn, group_id, expense_id, user.id)
    except ExpenseUnavailable as err:
        # Match history's 404 policy without revealing another group's records.
        raise HTTPException(status_code=404, detail="Expense not found") from err
    except psycopg.Error as err:
        raise HTTPException(
            status_code=503, detail="Deletion could not be confirmed. Reload or retry."
        ) from err
    return Response(status_code=204)
