import psycopg
from psycopg.rows import dict_row


class GroupNameConflict(ValueError):
    pass


def list_groups(conn: psycopg.Connection, user_id: int) -> list[dict]:
    """Search for groups that the user has joined"""
    with conn.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT DISTINCT g.id, g.name, g.created_by, g.created_at
            FROM groups as g
            LEFT JOIN groupmembers as gm ON g.id = gm.group_id
            WHERE g.created_by = %s OR gm.user_id = %s
            ORDER BY g.id
            """,
            (user_id, user_id),
        )
        return cursor.fetchall()


def get_group(conn: psycopg.Connection, group_id: int) -> dict | None:
    """Query and return None if not found"""
    with conn.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT id, name, created_by, created_at
            FROM groups
            WHERE id = %s
            """,
            (group_id,),
        )
        return cursor.fetchone()


def create_group(conn: psycopg.Connection, user_id: int, name: str) -> dict:
    """Create an empty group owned by the current user."""
    try:
        with conn.transaction(), conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                INSERT INTO groups (name, created_by)
                VALUES (%s, %s)
                RETURNING id, name, created_by, created_at
                """,
                (name, user_id),
            )
            group = cursor.fetchone()

            cursor.execute(
                """
                INSERT INTO groupmembers (group_id, user_id)
                VALUES (%s, %s)
                """,
                (group["id"], user_id),
            )
        conn.commit()
        return group
    except psycopg.errors.UniqueViolation as err:
        conn.rollback()
        raise GroupNameConflict("Group name already exists") from err


def delete_group(conn: psycopg.Connection, group_id: int) -> bool:
    """Delete a group; related memberships, expenses, and splits cascade."""
    cursor = conn.execute("DELETE FROM groups WHERE id = %s", (group_id,))
    conn.commit()
    return cursor.rowcount > 0


class MemberAlreadyExists(ValueError):
    pass


def user_exists(conn: psycopg.Connection, user_id: int) -> bool:
    """Check if the user exists"""
    row = conn.execute("SELECT id FROM users WHERE id = %s", (user_id,)).fetchone()
    return row is not None


def is_member(conn: psycopg.Connection, group_id: int, user_id: int) -> bool:
    """Check if the user belongs to the group"""
    row = conn.execute(
        "SELECT id FROM groupmembers WHERE group_id = %s AND user_id = %s", (group_id, user_id)
    ).fetchone()
    return row is not None


def list_members(conn: psycopg.Connection, group_id: int) -> list[dict]:
    """Get name and email of all members through users table"""
    with conn.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT gm.id, gm.group_id, u.email, gm.created_at, u.name, gm.user_id
            FROM groupmembers as gm
            JOIN users as u ON u.id = gm.user_id
            WHERE gm.group_id = %s
            ORDER BY gm.id
            """,
            (group_id,),
        )
        return cursor.fetchall()


def add_member(conn: psycopg.Connection, group_id: int, user_id: int) -> dict:
    """Add new member and return details including name and email"""
    try:
        with conn.transaction(), conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                WITH added AS (
                    INSERT INTO groupmembers (group_id, user_id)
                    VALUES (%s, %s)
                    ON CONFLICT (group_id, user_id) DO NOTHING
                    RETURNING id, group_id, user_id, created_at
                )
                SELECT a.id, a.group_id, a.user_id, u.name, u.email, a.created_at
                FROM added as a
                JOIN users as u ON u.id = a.user_id
                """,
                (group_id, user_id),
            )
            member = cursor.fetchone()
            if member is None:
                raise MemberAlreadyExists("User already exists in the group")
        conn.commit()
        return member
    except Exception:
        conn.rollback()
        raise


def remove_member(conn: psycopg.Connection, group_id: int, user_id: int) -> bool:
    """Remove a group-membership row without deleting the user account."""
    cursor = conn.execute(
        "DELETE FROM groupmembers WHERE group_id = %s AND user_id = %s",
        (group_id, user_id),
    )
    conn.commit()
    return cursor.rowcount > 0
