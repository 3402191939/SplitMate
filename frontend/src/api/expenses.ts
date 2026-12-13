import { apiFetch } from "./client";

/** The amount owed by one participant in an expense. */
export interface ExpenseSplit {
  userId: number;
  userName: string;
  shareCents: number;
}

/** One expense returned by the group expense-history endpoint. */
export interface Expense {
  id: number;
  groupId: number;
  expenseDate?: string;
  description: string;
  amountCents: number;
  payerId: number;
  payerName: string;
  createdAt: string;
  splits: ExpenseSplit[];
  tripId?: number | null;
}

/** Load the expenses belonging to one group. */
export function listExpenses(groupId: number): Promise<Expense[]> {
  return apiFetch<Expense[]>(`/groups/${groupId}/expenses`);
}
