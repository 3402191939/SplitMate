import { apiFetch } from "./client";

export interface Location {
  id: number;
  name: string;
}

export interface RouteStop {
  stopId: number;
  name: string;
  position: number;
}

export interface RouteSegment {
  fromStopId: number;
  toStopId: number;
  distanceMeters: number;
}

export interface RoutePreview {
  stops: RouteStop[];
  segments: RouteSegment[];
  totalDistanceMeters: number;
}

export interface PassengerUsage {
  userId: number;
  userName: string;
  pickupLocationId: number;
  dropoffLocationId: number;
  distanceMeters: number;
}

export interface CarpoolTrip {
  id: number;
  groupId: number;
  tripDate: string;
  description: string;
  locked: boolean;
  passengers: PassengerUsage[];
}

export function listLocations(): Promise<Location[]> {
  return apiFetch<Location[]>("/carpool/locations");
}

export function previewRoute(startId: number, endId: number): Promise<RoutePreview> {
  return apiFetch<RoutePreview>(`/carpool/route?startId=${startId}&endId=${endId}`);
}

export function listCarpoolTrips(groupId: number): Promise<CarpoolTrip[]> {
  return apiFetch<CarpoolTrip[]>(`/groups/${groupId}/carpool/trips`);
}

export function createCarpoolTrip(
  groupId: number,
  tripDate: string,
  description: string,
): Promise<{ id: number }> {
  return apiFetch<{ id: number }>(`/groups/${groupId}/carpool/trips`, {
    method: "POST",
    body: JSON.stringify({ tripDate, description }),
  });
}

export function recordMyUsage(
  groupId: number,
  tripId: number,
  pickupLocationId: number,
  dropoffLocationId: number,
): Promise<PassengerUsage> {
  return apiFetch<PassengerUsage>(`/groups/${groupId}/carpool/trips/${tripId}/usage/me`, {
    method: "PUT",
    body: JSON.stringify({ pickupLocationId, dropoffLocationId }),
  });
}

export function deleteMyUsage(groupId: number, tripId: number): Promise<void> {
  return apiFetch<void>(`/groups/${groupId}/carpool/trips/${tripId}/usage/me`, {
    method: "DELETE",
  });
}

export function deleteCarpoolTrip(groupId: number, tripId: number): Promise<void> {
  return apiFetch<void>(`/groups/${groupId}/carpool/trips/${tripId}`, { method: "DELETE" });
}
