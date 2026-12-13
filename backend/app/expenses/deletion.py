"""Delete an expense and its cascading splits in one database transaction."""

import psycopg


class ExpenseUnavailable(Exception):
    """The expense is missing, or the caller cannot access its group."""


def delete_expense(
    conn: psycopg.Connection,
    group_id: int,
    expense_id: int,
    user_id: int,
    *,
    trip_id: int | None = None,
) -> None:
    try:
        with conn.transaction():
            # Hold membership until deletion commits, including against concurrent removal.
            member = conn.execute(
                "SELECT id FROM groupmembers WHERE group_id = %s AND user_id = %s FOR SHARE",
                (group_id, user_id),
            ).fetchone()
            if member is None:
                raise ExpenseUnavailable

            # Links are immutable once created. Lock trip before deleting its expense,
            # matching creation and passenger-usage mutation lock order.
            link = conn.execute(
                "SELECT trip_id FROM carpool_trip_expenses "
                "WHERE expense_id = %s AND group_id = %s",
                (expense_id, group_id),
            ).fetchone()
            if trip_id is not None and (link is None or link[0] != trip_id):
                raise ExpenseUnavailable
            if link is not None:
                trip = conn.execute(
                    "SELECT id FROM carpool_trips WHERE id = %s AND group_id = %s FOR UPDATE",
                    (link[0], group_id),
                ).fetchone()
                if trip is None:
                    raise ExpenseUnavailable
            deleted = conn.execute(
                "DELETE FROM expenses WHERE id = %s AND group_id = %s RETURNING id",
                (expense_id, group_id),
            ).fetchone()
            if deleted is None:
                raise ExpenseUnavailable
            if link is not None:
                conn.execute(
                    "DELETE FROM carpool_trips WHERE id = %s AND group_id = %s",
                    (link[0], group_id),
                )
                # Trip deletion cascades to the unique passenger usage records.
            # expense_splits.expense_id has ON DELETE CASCADE in the shared migration.

        # Authentication may already have started a transaction on this connection.
        # Commit that outer transaction before the route reports success.
        conn.commit()
    except Exception:
        conn.rollback()
        raise
