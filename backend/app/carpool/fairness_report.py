"""Date-filtered carpool usage and persisted payment/share totals."""

from datetime import date

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import CurrentUser, get_current_user
from app.carpool.expense_service import require_members
from app.db import get_conn
from app.expenses.deletion import ExpenseUnavailable

router = APIRouter(prefix="/groups/{group_id}/carpool", tags=["fairness report"])


def group_report(conn, group_id, user_id, start: date | None, end: date | None):
    require_members(conn, group_id, user_id)
    if start is not None and end is not None and start > end:
        raise ValueError("Start date must be on or before end date")
    # Aggregate usage, payments and saved splits independently so neither money
    # nor mileage is multiplied by the number of passengers in a trip.
    rows = conn.execute(
        """
        WITH selected AS (
            SELECT t.id, e.id AS expense_id, e.payer_id, e.amount_cents
            FROM carpool_trips t
            JOIN carpool_trip_expenses c ON c.trip_id = t.id AND c.group_id = t.group_id
            JOIN expenses e ON e.id = c.expense_id
            WHERE t.group_id = %(group)s
              AND (%(start)s::date IS NULL OR t.trip_date >= %(start)s::date)
              AND (%(end)s::date IS NULL OR t.trip_date <= %(end)s::date)
        ), usage AS (
            SELECT p.user_id, COUNT(*) AS trips, SUM(p.distance_meters) AS metres
            FROM carpool_passenger_usage p JOIN selected t ON t.id = p.trip_id
            GROUP BY p.user_id
        ), paid AS (
            SELECT payer_id AS user_id, SUM(amount_cents) AS cents
            FROM selected GROUP BY payer_id
        ), shares AS (
            SELECT s.user_id, SUM(s.share_cents) AS cents
            FROM expense_splits s JOIN selected t ON t.expense_id = s.expense_id
            GROUP BY s.user_id
        ), people AS (
            SELECT user_id FROM groupmembers WHERE group_id = %(group)s
            UNION SELECT user_id FROM usage
            UNION SELECT user_id FROM paid
            UNION SELECT user_id FROM shares
        ), totals AS (
            SELECT COUNT(*) AS trips, COALESCE(SUM(amount_cents), 0) AS cents
            FROM selected
        )
        SELECT u.id, u.name, COALESCE(g.trips, 0), COALESCE(g.metres, 0),
               COALESCE(p.cents, 0), COALESCE(s.cents, 0),
               EXISTS (SELECT 1 FROM groupmembers m
                       WHERE m.group_id = %(group)s AND m.user_id = u.id),
               totals.trips, totals.cents
        FROM people JOIN users u ON u.id = people.user_id
        LEFT JOIN usage g ON g.user_id = u.id
        LEFT JOIN paid p ON p.user_id = u.id
        LEFT JOIN shares s ON s.user_id = u.id
        CROSS JOIN totals
        ORDER BY u.id
        """,
        {"group": group_id, "start": start, "end": end},
    ).fetchall()
    return {
        "groupId": group_id,
        "startDate": start,
        "endDate": end,
        "tripCount": rows[0][7] if rows else 0,
        "totalPaidCents": rows[0][8] if rows else 0,
        "totalDistanceMeters": sum(row[3] for row in rows),
        "members": [
            {
                "userId": row[0],
                "name": row[1],
                "tripCount": row[2],
                "distanceMeters": row[3],
                "paidCents": row[4],
                "shareCents": row[5],
                "creditCents": row[4] - row[5],
                "isCurrentMember": row[6],
            }
            for row in rows
        ],
    }


@router.get("/fairness-report")
def read_report(
    group_id: int,
    start: date | None = Query(default=None, alias="startDate"),
    end: date | None = Query(default=None, alias="endDate"),
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return group_report(conn, group_id, user.id, start, end)
    except ExpenseUnavailable as error:
        raise HTTPException(status_code=404, detail="Group not found") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except psycopg.Error as error:
        raise HTTPException(status_code=503, detail="Could not load fairness report") from error
