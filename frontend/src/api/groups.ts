import { apiFetch } from "./client";

export interface Group {
  id: number;
  name: string;
  created_by: number | null;
  created_at: string;
}

export interface GroupMember {
  id: number;
  group_id: number;
  user_id: number;
  name: string;
  email: string;
  created_at: string;
}

export function listGroups(): Promise<Group[]> {
  return apiFetch<Group[]>("/groups");
}

export function createGroup(name: string): Promise<Group> {
  return apiFetch<Group>("/groups", {
    method: "POST",
    body: JSON.stringify({ name }),
  });
}

export function deleteGroup(groupId: number): Promise<void> {
  return apiFetch<void>(`/groups/${groupId}`, { method: "DELETE" });
}

export function listGroupMembers(groupId: number): Promise<GroupMember[]> {
  return apiFetch<GroupMember[]>(`/groups/${groupId}/members`);
}

export function addGroupMember(groupId: number, userId: number): Promise<GroupMember> {
  return apiFetch<GroupMember>(`/groups/${groupId}/members`, {
    method: "POST",
    body: JSON.stringify({ user_id: userId }),
  });
}

export function removeGroupMember(groupId: number, userId: number): Promise<void> {
  return apiFetch<void>(`/groups/${groupId}/members/${userId}`, {
    method: "DELETE",
  });
}

export const listMembers = (groupId: number) =>
  apiFetch<Array<{ user_id: number; name: string }>>(`/groups/${groupId}/members`);
