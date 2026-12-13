import { apiFetch } from "./client";

export interface ExpenseUpdate {
  expenseDate?: string;
  description: string;
  amountCents: number;
  payerId: number;
  splits: { userId: number; shareCents: number }[];
}

export async function editExpense(
  groupId: number,
  expenseId: number,
  payload: ExpenseUpdate,
): Promise<void> {
  if (![groupId, expenseId].every((id) => Number.isSafeInteger(id) && id > 0)) {
    throw new Error("Invalid expense identifier");
  }
  await apiFetch<void>(`/groups/${groupId}/expenses/${expenseId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}
