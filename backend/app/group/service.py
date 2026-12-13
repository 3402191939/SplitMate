from app.group import repository


class InvalidGroupInput(Exception):
    pass


class GroupNotFound(Exception):
    pass


class UserNotFound(Exception):
    pass


class GroupPermissionDenied(Exception):
    pass


class GroupCreatorCannotBeRemoved(Exception):
    pass


def normalise_name(name: str) -> str:
    clean_name = name.strip()
    if not clean_name:
        raise InvalidGroupInput("Group name cannot be empty")
    if len(clean_name) > 200:
        raise InvalidGroupInput("Group name cannot exceed 200 characters")
    return clean_name


def create_group(conn, current_user_id: int, name: str) -> dict:
    clean_name = normalise_name(name)
    return repository.create_group(conn, current_user_id, clean_name)


def list_groups(conn, current_user_id: int) -> list[dict]:
    return repository.list_groups(conn, current_user_id)


def list_members(conn, group_id: int, current_user_id: int) -> list[dict]:
    group = repository.get_group(conn, group_id)
    if group is None:
        raise GroupNotFound("Group not found")
    if group["created_by"] != current_user_id and not repository.is_member(
        conn, group_id, current_user_id
    ):
        raise GroupPermissionDenied("Only the group owner or a group member can view members")
    return repository.list_members(conn, group_id)


def add_member(conn, group_id: int, current_user_id: int, target_user_id: int) -> dict:
    group = repository.get_group(conn, group_id)
    if group is None:
        raise GroupNotFound("Group not found")
    if group["created_by"] != current_user_id:
        raise GroupPermissionDenied("Only the group owner can add members")
    if not repository.user_exists(conn, target_user_id):
        raise UserNotFound("User not found")
    return repository.add_member(conn, group_id, target_user_id)


def delete_group(conn, group_id: int, current_user_id: int) -> bool:
    group = repository.get_group(conn, group_id)
    if group is None:
        raise GroupNotFound("Group not found")
    if group["created_by"] != current_user_id:
        raise GroupPermissionDenied("Only the group owner can delete the group")
    return repository.delete_group(conn, group_id)


def remove_member(conn, group_id: int, current_user_id: int, target_user_id: int) -> bool:
    group = repository.get_group(conn, group_id)
    if group is None:
        raise GroupNotFound("Group not found")
    if group["created_by"] != current_user_id:
        raise GroupPermissionDenied("Only the group owner can remove members")
    if group["created_by"] == target_user_id:
        raise GroupCreatorCannotBeRemoved("The group creator cannot be removed")
    return repository.remove_member(conn, group_id, target_user_id)
