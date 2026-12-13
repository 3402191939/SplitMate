"""List users for the local demo's identity switcher."""

import psycopg
from fastapi import APIRouter, Depends

from app.db import get_conn

router = APIRouter(prefix="/users", tags=["users"])


@router.get("")
def list_users(conn: psycopg.Connection = Depends(get_conn)) -> list[dict]:
    rows = conn.execute("SELECT id, name, email FROM users ORDER BY id ASC").fetchall()
    return [{"id": row[0], "name": row[1], "email": row[2]} for row in rows]
