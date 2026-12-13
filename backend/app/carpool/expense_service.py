"""Trip expenses share the ordinary ledger, but derive all splits on the server."""

from app.carpool.allocation import allocate_cents
from app.carpool.expense_models import TripExpenseCreate
from app.expenses.deletion import ExpenseUnavailable, delete_expense


def require_members(conn, group_id: int, user_id: int) -> set[int]:
    rows = conn.execute(
        "SELECT user_id FROM groupmembers WHERE group_id = %s ORDER BY user_id FOR SHARE",
        (group_id,),
    ).fetchall()
    members = {row[0] for row in rows}
    if user_id not in members:
        raise ExpenseUnavailable
    return members


def require_trip(conn, group_id: int, trip_id: int):
    row = conn.execute(
        "SELECT trip_date FROM carpool_trips WHERE id = %s AND group_id = %s FOR UPDATE",
        (trip_id, group_id),
    ).fetchone()
    if row is None:
        raise ExpenseUnavailable
    return row[0]


def insert_link(conn, group_id: int, trip_id: int, expense_id: int) -> None:
    conn.execute(
        "INSERT INTO carpool_trip_expenses (group_id, trip_id, expense_id) VALUES (%s, %s, %s)",
        (group_id, trip_id, expense_id),
    )


def create_trip_expense(
    conn, group_id: int, trip_id: int, user_id: int, payload: TripExpenseCreate
) -> int:
    try:
        with conn.transaction():
            members = require_members(conn, group_id, user_id)
            trip_date = require_trip(conn, group_id, trip_id)
            if conn.execute(
                "SELECT 1 FROM carpool_trip_expenses WHERE trip_id = %s", (trip_id,)
            ).fetchone():
                raise ValueError("This trip already has an expense. Use Edit to update your stops.")
            usage = conn.execute(
                "SELECT user_id, distance_meters FROM carpool_passenger_usage "
                "WHERE trip_id = %s ORDER BY user_id",
                (trip_id,),
            ).fetchall()
            passengers = {row[0] for row in usage}
            if payload.payerId not in passengers or payload.payerId not in members:
                raise ValueError("Payer must be a registered passenger and current group member")
            if not passengers <= members:
                raise ValueError("All passengers must be current group members to add an expense")
            shares = allocate_cents(payload.amountCents, usage)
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
                    trip_date,
                ),
            ).fetchone()[0]
            for passenger, share in shares.items():
                conn.execute(
                    "INSERT INTO expense_splits (expense_id, user_id, share_cents) "
                    "VALUES (%s, %s, %s)",
                    (expense_id, passenger, share),
                )
            insert_link(conn, group_id, trip_id, expense_id)
            conn.execute("UPDATE carpool_trips SET locked = TRUE WHERE id = %s", (trip_id,))
        conn.commit()
        return expense_id
    except Exception:
        conn.rollback()
        raise


def list_trip_expenses(conn, group_id: int, trip_id: int, user_id: int) -> list[dict]:
    require_members(conn, group_id, user_id)
    if (
        conn.execute(
            "SELECT 1 FROM carpool_trips WHERE id = %s AND group_id = %s", (trip_id, group_id)
        ).fetchone()
        is None
    ):
        raise ExpenseUnavailable
    rows = conn.execute(
        "SELECT e.id, e.description, e.amount_cents, e.payer_id, u.name, e.expense_date, "
        "(SELECT jsonb_agg(jsonb_build_object('userId', s.user_id, 'userName', p.name, "
        "'shareCents', s.share_cents) ORDER BY s.user_id) FROM expense_splits s "
        "JOIN users p ON p.id = s.user_id WHERE s.expense_id = e.id) "
        "FROM carpool_trip_expenses c JOIN expenses e ON e.id = c.expense_id "
        "JOIN users u ON u.id = e.payer_id WHERE c.group_id = %s AND c.trip_id = %s "
        "ORDER BY e.created_at DESC, e.id DESC",
        (group_id, trip_id),
    ).fetchall()
    return [
        {
            "id": row[0],
            "tripId": trip_id,
            "description": row[1],
            "amountCents": row[2],
            "payerId": row[3],
            "payerName": row[4],
            "expenseDate": row[5],
            "splits": row[6],
        }
        for row in rows
    ]


def delete_trip_expense(conn, group_id: int, trip_id: int, expense_id: int, user_id: int):
    delete_expense(conn, group_id, expense_id, user_id, trip_id=trip_id)
