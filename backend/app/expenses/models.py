"""Response models for group expense history."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


def _to_camel(field_name: str) -> str:
    first, *rest = field_name.split("_")
    return first + "".join(part.capitalize() for part in rest)


class ExpenseSplitRead(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=_to_camel,
        populate_by_name=True,
    )

    user_id: int
    user_name: str
    share_cents: int


class ExpenseHistoryRead(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=_to_camel,
        populate_by_name=True,
    )

    id: int
    group_id: int
    description: str
    amount_cents: int
    payer_id: int
    payer_name: str
    expense_date: date
    created_at: datetime
    splits: list[ExpenseSplitRead]
    trip_id: int | None = None
