import type { Expense } from "../../api/expenses";

export interface MemberBalance {
  userId: number;
  name: string;
  paidCents: number;
  shareCents: number;
  netCents: number;
}

/** Sum persisted integer cents; never round or redistribute saved splits. */
export function calculateBalances(expenses: Expense[]) {
  const members = new Map<number, MemberBalance>();
  function member(userId: number, name: string) {
    let value = members.get(userId);
    if (!value) {
      value = { userId, name, paidCents: 0, shareCents: 0, netCents: 0 };
      members.set(userId, value);
    }
    return value;
  }
  let totalCents = 0;
  for (const expense of expenses) {
    totalCents += expense.amountCents;
    member(expense.payerId, expense.payerName).paidCents += expense.amountCents;
    for (const split of expense.splits) {
      member(split.userId, split.userName).shareCents += split.shareCents;
    }
  }
  for (const value of members.values()) value.netCents = value.paidCents - value.shareCents;
  return { totalCents, members };
}

export function balanceAmount(cents: number) {
  const absolute = Math.abs(cents);
  return `${cents < 0 ? "−" : ""}AUD ${Math.floor(absolute / 100)}.${String(absolute % 100).padStart(2, "0")}`;
}
