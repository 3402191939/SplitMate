from scripts.migrate import reconcile_expense_rename


def test_legacy_migration_is_recognized_without_changing_expenses(db_conn):
    old = "0005-1_create_expenses.sql"
    new = "0006_create_expenses.sql"
    # Keep bookkeeping changes inside this test's outer transaction and roll them back.
    db_conn.execute("DELETE FROM schema_migrations WHERE version = %s", (new,))
    db_conn.execute(
        "INSERT INTO schema_migrations(version) VALUES (%s) ON CONFLICT DO NOTHING", (old,)
    )
    applied = {old}
    try:
        reconcile_expense_rename(db_conn, applied)
        assert new in applied
        assert (
            db_conn.execute(
                "SELECT count(*) FROM schema_migrations WHERE version = %s", (new,)
            ).fetchone()[0]
            == 1
        )
        reconcile_expense_rename(db_conn, applied)
        assert db_conn.execute("SELECT count(*) FROM expenses").fetchone()[0] == 0
    finally:
        db_conn.rollback()
