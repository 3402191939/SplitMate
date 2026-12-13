"""Database queries for group expense history."""

from dataclasses import dataclass
from datetime import date, datetime

import psycopg


@dataclass(frozen=True)
class ExpenseSplitItem:
    user_id: int
    user_name: str
    share_cents: int


@dataclass(frozen=True)
class ExpenseHistoryItem:
    id: int
    group_id: int
    description: str
    amount_cents: int
    payer_id: int
    payer_name: str
    expense_date: date
    created_at: datetime
    splits: list[ExpenseSplitItem]
    trip_id: int | None = None


def is_group_member(conn: psycopg.Connection, group_id: int, user_id: int) -> bool:
    row = conn.execute(
        "SELECT 1 FROM groupmembers WHERE group_id = %s AND user_id = %s",
        (group_id, user_id),
    ).fetchone()
    return row is not None


def list_group_expenses(conn: psycopg.Connection, group_id: int) -> list[ExpenseHistoryItem]:
    rows = conn.execute(
        "SELECT e.id, e.group_id, e.description, e.amount_cents, "
        "e.payer_id, payer.name, e.created_at, e.expense_date, "
        "COALESCE("
        "jsonb_agg("
        "jsonb_build_object("
        "'user_id', split.user_id, "
        "'user_name', participant.name, "
        "'share_cents', split.share_cents"
        ") ORDER BY split.user_id"
        ") FILTER (WHERE split.user_id IS NOT NULL), "
        "'[]'::jsonb"
        ") AS splits, "
        "(SELECT c.trip_id FROM carpool_trip_expenses c WHERE c.expense_id = e.id) "
        "FROM expenses AS e "
        "JOIN users AS payer ON payer.id = e.payer_id "
        "LEFT JOIN expense_splits AS split ON split.expense_id = e.id "
        "LEFT JOIN users AS participant ON participant.id = split.user_id "
        "WHERE e.group_id = %s "
        "GROUP BY e.id, e.group_id, e.description, e.amount_cents, "
        "e.payer_id, payer.name, e.created_at, e.expense_date "
        "ORDER BY e.expense_date DESC, e.created_at DESC, e.id DESC",
        (group_id,),
    ).fetchall()
    return [
        ExpenseHistoryItem(
            id=row[0],
            group_id=row[1],
            description=row[2],
            amount_cents=row[3],
            payer_id=row[4],
            payer_name=row[5],
            created_at=row[6],
            expense_date=row[7],
            trip_id=row[9],
            splits=[
                ExpenseSplitItem(
                    user_id=split["user_id"],
                    user_name=split["user_name"],
                    share_cents=split["share_cents"],
                )
                for split in row[8]
            ],
        )
        for row in rows
    ]
