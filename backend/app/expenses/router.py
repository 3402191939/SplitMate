import psycopg
from fastapi import APIRouter, Depends, HTTPException

from app.auth import CurrentUser, get_current_user
from app.db import get_conn
from app.expenses import service
from app.expenses.models import ExpenseHistoryRead
from app.expenses.service import GroupAccessDenied

router = APIRouter(prefix="/groups", tags=["expenses"])


@router.get("/{group_id}/expenses", response_model=list[ExpenseHistoryRead])
def list_group_expenses(
    group_id: int,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return service.list_group_expenses(conn, group_id, user.id)
    except GroupAccessDenied as exc:
        raise HTTPException(status_code=404, detail="Group not found") from exc
