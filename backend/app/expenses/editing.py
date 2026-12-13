"""Validate and atomically replace an expense and its participant shares."""

from datetime import date
from typing import Annotated, Self

import psycopg
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.expenses.dates import validate_expense_date
from app.expenses.deletion import ExpenseUnavailable

PositiveId = Annotated[int, Field(strict=True, gt=0, le=2147483647)]
Cents = Annotated[int, Field(strict=True, ge=0, le=2147483647)]


class SplitUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    userId: PositiveId
    shareCents: Cents


class ExpenseUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expenseDate: date | None = None
    description: str = Field(min_length=1)
    amountCents: Annotated[int, Field(strict=True, gt=0, le=2147483647)]
    payerId: PositiveId
    splits: list[SplitUpdate] = Field(min_length=1)

    @field_validator("expenseDate", mode="before")
    @classmethod
    def parse_expense_date(cls, value: object) -> date:
        return validate_expense_date(value)

    @field_validator("description")
    @classmethod
    def trim_description(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Description cannot be blank")
        return value

    @model_validator(mode="after")
    def validate_shares(self) -> Self:
        if len({split.userId for split in self.splits}) != len(self.splits):
            raise ValueError("Each participant must appear once")
        if sum(split.shareCents for split in self.splits) != self.amountCents:
            raise ValueError("Shares must add up to the expense amount")
        return self


class CarpoolExpenseLocked(Exception):
    pass


class InvalidExpenseMembers(ValueError):
    pass


def update_expense(
    conn: psycopg.Connection,
    group_id: int,
    expense_id: int,
    user_id: int,
    payload: ExpenseUpdate,
) -> None:
    try:
        with conn.transaction():
            members = conn.execute(
                "SELECT user_id FROM groupmembers WHERE group_id = %s "
                "ORDER BY user_id FOR SHARE",
                (group_id,),
            ).fetchall()
            member_ids = {row[0] for row in members}
            if user_id not in member_ids:
                raise ExpenseUnavailable
            expense = conn.execute(
                "SELECT id FROM expenses WHERE id = %s AND group_id = %s FOR UPDATE",
                (expense_id, group_id),
            ).fetchone()
            if expense is None:
                raise ExpenseUnavailable
            if conn.execute(
                "SELECT 1 FROM carpool_trip_expenses WHERE expense_id = %s", (expense_id,)
            ).fetchone():
                raise CarpoolExpenseLocked(
                    "Use the Custom expense editor to update your own stops."
                )
            required = {payload.payerId} | {split.userId for split in payload.splits}
            if not required <= member_ids:
                raise InvalidExpenseMembers("Payer and participants must belong to the group")
            conn.execute(
                "UPDATE expenses SET description = %s, amount_cents = %s, payer_id = %s, "
                "expense_date = COALESCE(%s, expense_date), updated_at = CURRENT_TIMESTAMP "
                "WHERE id = %s AND group_id = %s",
                (
                    payload.description,
                    payload.amountCents,
                    payload.payerId,
                    payload.expenseDate,
                    expense_id,
                    group_id,
                ),
            )
            conn.execute("DELETE FROM expense_splits WHERE expense_id = %s", (expense_id,))
            for split in payload.splits:
                conn.execute(
                    "INSERT INTO expense_splits (expense_id, user_id, share_cents) "
                    "VALUES (%s, %s, %s)",
                    (expense_id, split.userId, split.shareCents),
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
