"""Exercises group and membership flows through HTTP and the test database."""


def test_create_group_adds_owner_as_member(client, seeded_user):
    headers = {"X-User-Id": str(seeded_user)}

    created_response = client.post("/groups", json={"name": "Flatmates"}, headers=headers)
    assert created_response.status_code == 201
    created = created_response.json()
    assert created["name"] == "Flatmates"
    assert created["created_by"] == seeded_user

    groups_response = client.get("/groups", headers=headers)
    assert groups_response.status_code == 200
    assert [group["id"] for group in groups_response.json()] == [created["id"]]

    members_response = client.get(f"/groups/{created['id']}/members", headers=headers)
    assert members_response.status_code == 200
    assert [member["user_id"] for member in members_response.json()] == [seeded_user]


def test_owner_can_add_another_user_to_group(client, db_conn, seeded_user):
    other_user = db_conn.execute(
        "INSERT INTO users (name, email) VALUES (%s, %s) RETURNING id",
        ("Other User", "other.user@example.com"),
    ).fetchone()[0]
    db_conn.commit()
    headers = {"X-User-Id": str(seeded_user)}
    group = client.post("/groups", json={"name": "Trip"}, headers=headers).json()

    response = client.post(
        f"/groups/{group['id']}/members", json={"user_id": other_user}, headers=headers
    )
    assert response.status_code == 201
    assert response.json()["user_id"] == other_user
    assert response.json()["name"] == "Other User"
    members_response = client.get(f"/groups/{group['id']}/members", headers=headers)
    assert [member["user_id"] for member in members_response.json()] == [
        seeded_user,
        other_user,
    ]


def test_group_name_must_not_be_blank(client, seeded_user):
    response = client.post("/groups", json={"name": "   "}, headers={"X-User-Id": str(seeded_user)})
    assert response.status_code == 422


def test_non_owner_cannot_add_group_member(client, db_conn, seeded_user):
    other_user = db_conn.execute(
        "INSERT INTO users (name, email) VALUES (%s, %s) RETURNING id",
        ("Other User", "other.user@example.com"),
    ).fetchone()[0]
    db_conn.commit()
    group = client.post(
        "/groups", json={"name": "Trip"}, headers={"X-User-Id": str(seeded_user)}
    ).json()

    response = client.post(
        f"/groups/{group['id']}/members",
        json={"user_id": other_user},
        headers={"X-User-Id": str(other_user)},
    )
    assert response.status_code == 403


def test_owner_can_remove_member_without_deleting_user_or_expense_history(
    client, db_conn, seeded_user
):
    other_user = db_conn.execute(
        "INSERT INTO users (name, email) VALUES (%s, %s) RETURNING id",
        ("Other User", "other.user@example.com"),
    ).fetchone()[0]
    db_conn.commit()
    headers = {"X-User-Id": str(seeded_user)}
    group = client.post("/groups", json={"name": "Trip"}, headers=headers).json()
    client.post(f"/groups/{group['id']}/members", json={"user_id": other_user}, headers=headers)
    expense_id = db_conn.execute(
        "INSERT INTO expenses (group_id, description, amount_cents, payer_id, created_by) "
        "VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (group["id"], "Dinner", 1000, seeded_user, seeded_user),
    ).fetchone()[0]
    db_conn.execute(
        "INSERT INTO expense_splits (expense_id, user_id, share_cents) VALUES (%s, %s, %s)",
        (expense_id, other_user, 1000),
    )
    db_conn.commit()

    response = client.delete(f"/groups/{group['id']}/members/{other_user}", headers=headers)

    assert response.status_code == 204
    assert db_conn.execute("SELECT id FROM users WHERE id = %s", (other_user,)).fetchone()
    assert db_conn.execute(
        "SELECT user_id FROM expense_splits WHERE expense_id = %s", (expense_id,)
    ).fetchone() == (other_user,)
    remaining_members = client.get(f"/groups/{group['id']}/members", headers=headers).json()
    assert [member["user_id"] for member in remaining_members] == [seeded_user]


def test_owner_cannot_remove_themselves_from_group(client, seeded_user):
    headers = {"X-User-Id": str(seeded_user)}
    group = client.post("/groups", json={"name": "Trip"}, headers=headers).json()

    response = client.delete(f"/groups/{group['id']}/members/{seeded_user}", headers=headers)

    assert response.status_code == 409
    members = client.get(f"/groups/{group['id']}/members", headers=headers).json()
    assert members[0]["user_id"] == seeded_user


def test_non_owner_cannot_remove_member_or_delete_group(client, db_conn, seeded_user):
    other_user = db_conn.execute(
        "INSERT INTO users (name, email) VALUES (%s, %s) RETURNING id",
        ("Other User", "other.user@example.com"),
    ).fetchone()[0]
    db_conn.commit()
    owner_headers = {"X-User-Id": str(seeded_user)}
    group = client.post("/groups", json={"name": "Trip"}, headers=owner_headers).json()
    client.post(
        f"/groups/{group['id']}/members",
        json={"user_id": other_user},
        headers=owner_headers,
    )

    remove_response = client.delete(
        f"/groups/{group['id']}/members/{seeded_user}",
        headers={"X-User-Id": str(other_user)},
    )
    delete_response = client.delete(
        f"/groups/{group['id']}", headers={"X-User-Id": str(other_user)}
    )

    assert remove_response.status_code == 403
    assert delete_response.status_code == 403
    assert db_conn.execute("SELECT id FROM groups WHERE id = %s", (group["id"],)).fetchone()


def test_deleting_group_cascades_members_expenses_and_splits_but_keeps_users(
    client, db_conn, seeded_user
):
    other_user = db_conn.execute(
        "INSERT INTO users (name, email) VALUES (%s, %s) RETURNING id",
        ("Other User", "other.user@example.com"),
    ).fetchone()[0]
    db_conn.commit()
    headers = {"X-User-Id": str(seeded_user)}
    group = client.post("/groups", json={"name": "Trip"}, headers=headers).json()
    client.post(f"/groups/{group['id']}/members", json={"user_id": other_user}, headers=headers)
    expense_id = db_conn.execute(
        "INSERT INTO expenses (group_id, description, amount_cents, payer_id, created_by) "
        "VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (group["id"], "Dinner", 1000, seeded_user, seeded_user),
    ).fetchone()[0]
    db_conn.execute(
        "INSERT INTO expense_splits (expense_id, user_id, share_cents) VALUES (%s, %s, %s)",
        (expense_id, other_user, 1000),
    )
    db_conn.commit()

    response = client.delete(f"/groups/{group['id']}", headers=headers)

    assert response.status_code == 204
    assert db_conn.execute("SELECT id FROM groups WHERE id = %s", (group["id"],)).fetchone() is None
    assert (
        db_conn.execute(
            "SELECT id FROM groupmembers WHERE group_id = %s", (group["id"],)
        ).fetchone()
        is None
    )
    assert (
        db_conn.execute("SELECT id FROM expenses WHERE group_id = %s", (group["id"],)).fetchone()
        is None
    )
    assert (
        db_conn.execute(
            "SELECT expense_id FROM expense_splits WHERE expense_id = %s", (expense_id,)
        ).fetchone()
        is None
    )
    assert db_conn.execute("SELECT id FROM users ORDER BY id").fetchall() == [
        (seeded_user,),
        (other_user,),
    ]
