"""Calendar expense dates are separate from immutable creation timestamps."""

import re
from datetime import date, datetime
from zoneinfo import ZoneInfo


def today_in_sydney() -> date:
    return datetime.now(ZoneInfo("Australia/Sydney")).date()


def validate_expense_date(value: object) -> date:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Expense date must be YYYY-MM-DD")
    parsed = date.fromisoformat(value)
    if parsed > today_in_sydney():
        raise ValueError("Expense date cannot be in the future.")
    return parsed
