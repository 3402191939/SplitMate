import { apiFetch } from "./client";

export interface TripExpense {
  id: number;
  tripId: number;
  description: string;
  amountCents: number;
  payerId: number;
  payerName: string;
  expenseDate: string;
  splits: Array<{ userId: number; userName: string; shareCents: number }>;
}

export interface CarpoolCredit {
  userId: number;
  name: string;
  paidCents: number;
  shareCents: number;
  creditCents: number;
}

const path = (groupId: number, tripId: number) =>
  `/groups/${groupId}/carpool/trips/${tripId}/expenses`;

export function listTripExpenses(groupId: number, tripId: number) {
  return apiFetch<TripExpense[]>(path(groupId, tripId));
}

export function createTripExpense(
  groupId: number,
  tripId: number,
  payload: { description: string; amountCents: number; payerId: number },
) {
  return apiFetch<{ id: number }>(path(groupId, tripId), {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function deleteTripExpense(groupId: number, tripId: number, expenseId: number) {
  return apiFetch<void>(`${path(groupId, tripId)}/${expenseId}`, {
    method: "DELETE",
  });
}

export function listCarpoolCredits(groupId: number) {
  return apiFetch<{ groupId: number; members: CarpoolCredit[] }>(
    `/groups/${groupId}/carpool/credits`,
  );
}
