import psycopg
from fastapi import APIRouter, Depends, HTTPException

from app.auth import CurrentUser, get_current_user
from app.db import get_conn
from app.group import service
from app.group.models import GroupCreate, GroupRead, MemberCreate, MemberRead
from app.group.repository import GroupNameConflict, MemberAlreadyExists

router = APIRouter(prefix="/groups", tags=["groups"])


@router.get("", response_model=list[GroupRead])
def list_groups(
    conn: psycopg.Connection = Depends(get_conn), user: CurrentUser = Depends(get_current_user)
):
    return service.list_groups(conn, user.id)


@router.post("", response_model=GroupRead, status_code=201)
def create_group(
    payload: GroupCreate,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return service.create_group(conn, user.id, payload.name)
    except service.InvalidGroupInput as err:
        raise HTTPException(status_code=422, detail=str(err)) from err
    except GroupNameConflict as err:
        raise HTTPException(status_code=409, detail=str(err)) from err


@router.delete("/{group_id}", status_code=204)
def delete_group(
    group_id: int,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        deleted = service.delete_group(conn, group_id, user.id)
    except service.GroupNotFound as err:
        raise HTTPException(status_code=404, detail=str(err)) from err
    except service.GroupPermissionDenied as err:
        raise HTTPException(status_code=403, detail=str(err)) from err
    if not deleted:
        raise HTTPException(status_code=404, detail="Group not found")


@router.get("/{group_id}/members", response_model=list[MemberRead])
def list_members(
    group_id: int,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return service.list_members(conn, group_id, user.id)
    except service.GroupNotFound as err:
        raise HTTPException(status_code=404, detail=str(err)) from err
    except service.GroupPermissionDenied as err:
        raise HTTPException(status_code=403, detail=str(err)) from err


@router.post("/{group_id}/members", response_model=MemberRead, status_code=201)
def add_member(
    group_id: int,
    payload: MemberCreate,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return service.add_member(conn, group_id, user.id, payload.user_id)
    except (service.GroupNotFound, service.UserNotFound) as err:
        raise HTTPException(status_code=404, detail=str(err)) from err
    except service.GroupPermissionDenied as err:
        raise HTTPException(status_code=403, detail=str(err)) from err
    except MemberAlreadyExists as err:
        raise HTTPException(status_code=409, detail=str(err)) from err


@router.delete("/{group_id}/members/{member_user_id}", status_code=204)
def remove_member(
    group_id: int,
    member_user_id: int,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser = Depends(get_current_user),
):
    try:
        removed = service.remove_member(conn, group_id, user.id, member_user_id)
    except service.GroupNotFound as err:
        raise HTTPException(status_code=404, detail=str(err)) from err
    except service.GroupPermissionDenied as err:
        raise HTTPException(status_code=403, detail=str(err)) from err
    except service.GroupCreatorCannotBeRemoved as err:
        raise HTTPException(status_code=409, detail=str(err)) from err
    if not removed:
        raise HTTPException(status_code=404, detail="Group member not found")
