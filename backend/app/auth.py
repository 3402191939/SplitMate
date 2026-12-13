"""Resolve the current user for local demos.

The X-User-Id header selects a user, with the first seeded user as the
fallback. Routers share the get_current_user dependency.
"""

from dataclasses import dataclass

import psycopg
from fastapi import Depends, Header, HTTPException

from app.db import get_conn


@dataclass(frozen=True)
class CurrentUser:
    id: int
    name: str
    email: str


def get_current_user(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    conn: psycopg.Connection = Depends(get_conn),
) -> CurrentUser:
    if x_user_id is not None:
        row = conn.execute(
            "SELECT id, name, email FROM users WHERE id = %s",
            (x_user_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=401, detail="Unknown X-User-Id")
        return CurrentUser(id=row[0], name=row[1], email=row[2])

    row = conn.execute("SELECT id, name, email FROM users ORDER BY id ASC LIMIT 1").fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="No users are seeded yet")
    return CurrentUser(id=row[0], name=row[1], email=row[2])
