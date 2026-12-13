"""Business operations for viewing expenses in a group."""

from app.expenses import repository
from app.expenses.repository import ExpenseHistoryItem


class GroupAccessDenied(PermissionError):
    pass


def list_group_expenses(conn, group_id: int, user_id: int) -> list[ExpenseHistoryItem]:
    if not repository.is_group_member(conn, group_id, user_id):
        raise GroupAccessDenied
    return repository.list_group_expenses(conn, group_id)
