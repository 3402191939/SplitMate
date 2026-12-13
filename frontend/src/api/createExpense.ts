import { apiFetch } from "./client";

export interface ExpenseCreate {
  expenseDate?: string;
  description: string;
  amountCents: number;
  payerId: number;
  splits: { userId: number; shareCents: number }[];
}

export function createExpense(groupId: number, payload: ExpenseCreate) {
  return apiFetch<{ id: number }>(`/groups/${groupId}/expenses`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
