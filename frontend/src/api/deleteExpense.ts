import { apiFetch } from "./client";

/** Resolves only after the server confirms deletion; 204 has no JSON body. */
export function deleteExpense(groupId: number, expenseId: number): Promise<void> {
  if (
    !Number.isSafeInteger(groupId) ||
    groupId <= 0 ||
    !Number.isSafeInteger(expenseId) ||
    expenseId <= 0
  ) {
    return Promise.reject(new Error("Invalid group or expense ID"));
  }
  return apiFetch<void>(`/groups/${groupId}/expenses/${expenseId}`, {
    method: "DELETE",
  });
}
