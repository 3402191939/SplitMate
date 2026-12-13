import { apiFetch } from "./client";

export interface FairnessMember {
  userId: number;
  name: string;
  tripCount: number;
  distanceMeters: number;
  paidCents: number;
  shareCents: number;
  creditCents: number;
  isCurrentMember: boolean;
}

export interface FairnessReportData {
  groupId: number;
  startDate: string | null;
  endDate: string | null;
  tripCount: number;
  totalDistanceMeters: number;
  totalPaidCents: number;
  members: FairnessMember[];
}

export function loadFairnessReport(groupId: number, startDate = "", endDate = "") {
  const query = new URLSearchParams();
  if (startDate) query.set("startDate", startDate);
  if (endDate) query.set("endDate", endDate);
  const suffix = query.size ? `?${query.toString()}` : "";
  return apiFetch<FairnessReportData>(`/groups/${groupId}/carpool/fairness-report${suffix}`);
}
