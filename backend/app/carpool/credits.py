"""Cumulative carpool credits; ordinary expenses do not enter this ledger."""

import psycopg
from fastapi import APIRouter, Depends

from app.auth import CurrentUser, get_current_user
from app.carpool.expense_router import raise_http
from app.carpool.expense_service import require_members
from app.db import get_conn
from app.expenses.deletion import ExpenseUnavailable

router = APIRouter(prefix="/groups/{group_id}/carpool", tags=["carpool credits"])


def group_credits(conn, group_id: int, user_id: int) -> dict:
    require_members(conn, group_id, user_id)
    # Aggregate payments and shares separately: joining splits before summing
    # payments would count one payment once for every passenger.
    rows = conn.execute(
        """
        WITH linked AS (
            SELECT e.id, e.payer_id, e.amount_cents
            FROM carpool_trip_expenses c JOIN expenses e ON e.id = c.expense_id
            WHERE c.group_id = %(group)s
        ), paid AS (
            SELECT payer_id AS user_id, SUM(amount_cents) AS cents
            FROM linked GROUP BY payer_id
        ), shares AS (
            SELECT s.user_id, SUM(s.share_cents) AS cents
            FROM expense_splits s JOIN linked e ON e.id = s.expense_id
            GROUP BY s.user_id
        ), people AS (
            SELECT user_id FROM groupmembers WHERE group_id = %(group)s
            UNION
            SELECT p.user_id FROM carpool_passenger_usage p
            JOIN carpool_trips t ON t.id = p.trip_id WHERE t.group_id = %(group)s
            UNION SELECT user_id FROM paid
            UNION SELECT user_id FROM shares
        )
        SELECT u.id, u.name, COALESCE(p.cents, 0), COALESCE(s.cents, 0)
        FROM people JOIN users u ON u.id = people.user_id
        LEFT JOIN paid p ON p.user_id = u.id
        LEFT JOIN shares s ON s.user_id = u.id
        ORDER BY u.id
        """,
        {"group": group_id},
    ).fetchall()
    return {
        "groupId": group_id,
        "members": [
            {
                "userId": row[0],
                "name": row[1],
                "paidCents": row[2],
                "shareCents": row[3],
                "creditCents": row[2] - row[3],
            }
            for row in rows
        ],
    }


@router.get("/credits")
def read_credits(
    group_id: int,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return group_credits(conn, group_id, user.id)
    except (ExpenseUnavailable, psycopg.Error) as error:
        raise_http(error)
