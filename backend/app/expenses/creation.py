"""Validate and atomically record expenses using the shared cents schema."""

from datetime import date
from typing import Annotated, Self

import psycopg
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.expenses.dates import today_in_sydney, validate_expense_date

PositiveId = Annotated[int, Field(strict=True, gt=0, le=2147483647)]
Cents = Annotated[int, Field(strict=True, ge=0, le=2147483647)]


class SplitCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    userId: PositiveId
    shareCents: Cents


class ExpenseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expenseDate: date = Field(default_factory=today_in_sydney)
    description: str = Field(min_length=1, max_length=1000)
    amountCents: Annotated[int, Field(strict=True, gt=0, le=2147483647)]
    payerId: PositiveId
    splits: list[SplitCreate] = Field(min_length=1)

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


class GroupUnavailable(Exception):
    pass


class InvalidExpenseMembers(ValueError):
    pass


def create_expense(
    conn: psycopg.Connection, group_id: int, user_id: int, payload: ExpenseCreate
) -> int:
    try:
        with conn.transaction():
            rows = conn.execute(
                "SELECT user_id FROM groupmembers WHERE group_id = %s "
                "ORDER BY user_id FOR SHARE",
                (group_id,),
            ).fetchall()
            members = {row[0] for row in rows}
            if user_id not in members:
                raise GroupUnavailable
            required = {payload.payerId} | {split.userId for split in payload.splits}
            if not required <= members:
                raise InvalidExpenseMembers("Payer and participants must belong to the group")
            row = conn.execute(
                "INSERT INTO expenses (group_id, description, amount_cents, payer_id, "
                "created_by, expense_date) VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
                (
                    group_id,
                    payload.description,
                    payload.amountCents,
                    payload.payerId,
                    user_id,
                    payload.expenseDate,
                ),
            ).fetchone()
            expense_id = row[0]
            for split in payload.splits:
                conn.execute(
                    "INSERT INTO expense_splits (expense_id, user_id, share_cents) "
                    "VALUES (%s, %s, %s)",
                    (expense_id, split.userId, split.shareCents),
                )
        conn.commit()
        return expense_id
    except Exception:
        conn.rollback()
        raise
