# Trip and Usage API Contract

The examples use illustrative IDs and describe the JSON shapes defined by the application.

## 1. Which workflow the frontend uses

The active Custom split form is `frontend/src/features/carpool/CarpoolExpenseForm.tsx`.

1. Load locations with `GET /carpool/locations`.
2. Preview mileage with `GET /carpool/route?startId=...&endId=...`.
3. Create a trip, initial usage and expense together using `POST /groups/{groupId}/carpool/entries`.
4. When editing, load trip records with `GET /groups/{groupId}/carpool/trips` and find the trip using the expense history's `tripId`.
5. Save only the current user's new stops with `PUT /groups/{groupId}/carpool/entries/{expenseId}`. The final path parameter is an EXPENSE ID, not a trip ID.
6. The form calls `onSaved()` after saving. Its registered-passenger display reads `passengers[].distanceMeters` from trip data. The entry POST/PUT response itself does not contain mileage.

The independent Trip/Usage endpoints are also registered. Their TypeScript wrappers exist in `frontend/src/api/carpool.ts`, but no component in the `frontend/src` calls `createCarpoolTrip`, `recordMyUsage`, `deleteMyUsage` or `deleteCarpoolTrip`. Therefore, do not describe `PUT .../usage/me` as the active Custom split save request.

## 2. Common conventions

- API origin: `VITE_API_URL`, falling back to `http://localhost:8000` in `frontend/src/api/client.ts`.
- JSON field names: camelCase on the wire. Backend snake_case storage/model names are not frontend request names.
- IDs: send JSON numbers representing positive integers. Form selections are strings internally but are converted with `Number(...)` before sending.
- Dates: frontend calendar strings in `YYYY-MM-DD` format. A trip response uses `tripDate`; an entry creation request uses `expenseDate`.
- Distances: integer metres. Convert to kilometres for display with `/ 1000`.
- Amounts: integer AUD cents. For example, `3000` represents AUD 30.00.
- Identity: `apiFetch` supplies `X-User-Id` when a user is selected. This header selects a demo user for local development. The backend falls back to the first seeded user if the header is absent.
- Requests with bodies use `Content-Type: application/json`.
- Resolve real IDs from actual users, group membership and the locations API. All IDs and names in the examples are illustrative and require matching records.

## 3. Field agreement

| Field | JSON type | Producer and consumer agreement |
| --- | --- | --- |
| `pickupLocationId` | integer | Frontend sends `Number(pickup)`; entry and usage models use this exact name/alias. |
| `dropoffLocationId` | integer | Frontend sends `Number(dropoff)`; entry and usage models use this exact name/alias. |
| `expenseDate` | string | Entry creation uses this field. Backend validates calendar format and rejects future Sydney dates; it also becomes the stored trip date. |
| `tripDate` | string | Standalone trip creation and trip reads use this field; `CarpoolTrip.tripDate` agrees with `TripRead`. |
| `amountCents` | integer | Sent on entry creation after `parseAmountCents`; backend requires 1 to 2147483647. |
| `payerId` | integer | Entry creation requires the payer to be the current user, who is the initial passenger; frontend initially selects that user. |
| `description` | string | Sent trimmed; backend checks 1-1000 characters after trimming. |
| `id` in an entry response | integer | Expense ID, NOT trip ID. |
| `tripId` in an entry response | integer | Associated trip ID. |
| `id` in a trip response | integer | Trip ID. |
| `groupId` | integer | `TripRead` alias matches `CarpoolTrip.groupId`. |
| `locked` | boolean | Trip state used by the independent usage endpoints; it does not prohibit the explicit integrated entry-edit path. |
| `passengers` | array | Contains passenger usage objects; `TripRead` agrees with `CarpoolTrip`. |
| `userId` | integer | Comes from stored usage/current identity, not from the entry edit body. |
| `userName` | string | Backend response alias agrees with `PassengerUsage.userName`. |
| `distanceMeters` | integer | Saved usage distance; backend computes it. Frontend reads it and displays `/ 1000` km. |
| `totalDistanceMeters` | integer | Route-preview total; distinct from the passenger usage field `distanceMeters`. |
| `stopId` | integer | Route preview stop object, distinct from a location list item's `id`. |

## 4. Active UI request and response examples

Each example shows an expected shape. The IDs, names and values illustrate the contract; generated IDs and actual mileage depend on the database. A distance of 5520 metres illustrates the seeded Central Station to Kensington (High Street) connection; do not assume the illustrative location IDs below identify those locations in an existing database.

### A. Load available locations

```http
GET /carpool/locations
X-User-Id: 1
```

Expected `200` response (illustrative subset of a larger list):

```json
[
  { "id": 101, "name": "Central Station" },
  { "id": 108, "name": "Kensington (High Street)" }
]
```

The form uses location `id` for selections and `name` for labels.

### B. Preview a passenger's route

```http
GET /carpool/route?startId=101&endId=108
X-User-Id: 1
```

Expected `200` response for this illustrative direct-path case:

```json
{
  "stops": [
    { "stopId": 101, "name": "Central Station", "position": 0 },
    { "stopId": 108, "name": "Kensington (High Street)", "position": 1 }
  ],
  "segments": [
    { "fromStopId": 101, "toStopId": 108, "distanceMeters": 5520 }
  ],
  "totalDistanceMeters": 5520
}
```

Preview query keys are `startId`/`endId`. Saving uses `pickupLocationId`/`dropoffLocationId`. The source intentionally uses different names at these two boundaries. Route stop positions start at 0 in `service.plan_route()`.

### C. Create a Custom split entry

```http
POST /groups/7/carpool/entries
Content-Type: application/json
X-User-Id: 1
```

```json
{
  "description": "Station carpool",
  "amountCents": 3000,
  "payerId": 1,
  "expenseDate": "2026-11-17",
  "pickupLocationId": 101,
  "dropoffLocationId": 108
}
```

Expected `201` response:

```json
{ "id": 81, "tripId": 41 }
```

Do not submit `tripId`, `userId`, `distanceMeters`, `routeId` or `splits`. `CarpoolEntry` inherits `extra="forbid"`. It computes usage and shares on the server. The user must be a current member of group 7 and must be the initial payer/passenger.

### D. Read saved passenger usage

```http
GET /groups/7/carpool/trips
X-User-Id: 1
```

Expected `200` response (one illustrative trip):

```json
[
  {
    "id": 41,
    "groupId": 7,
    "tripDate": "2026-11-17",
    "description": "Station carpool",
    "locked": true,
    "passengers": [
      {
        "userId": 1,
        "userName": "Joy",
        "pickupLocationId": 101,
        "dropoffLocationId": 108,
        "distanceMeters": 5520
      }
    ]
  }
]
```

The list is ordered by trip date descending, then trip ID descending. An empty group history returns `[]`. `GET /groups/7/carpool/trips/41` returns the same trip object without the outer array.

The input changes from `expenseDate` to the trip read field `tripDate`. The preview value is `totalDistanceMeters`; the saved passenger value is `distanceMeters`. The browser must not expect these pairs to have the same field name.

### E. Update or add the current passenger through Edit

```http
PUT /groups/7/carpool/entries/81
Content-Type: application/json
X-User-Id: 1
```

```json
{ "pickupLocationId": 101, "dropoffLocationId": 108 }
```

Expected `200` response:

```json
{ "id": 81, "tripId": 41 }
```

The URL uses expense ID `81`. The body contains ONLY the two location IDs. It cannot change metadata, amount, payer or another user's identity. Saving replaces the current user's usage and recalculates stored shares in a transaction. This explicit edit path is allowed after an expense exists even though the separate `/usage/me` path is locked.

## 5. Independent Trip and Usage interfaces

These remain registered in `backend/app/carpool/trip_router.py`; wrappers remain in `frontend/src/api/carpool.ts`.

### Create a standalone trip

```http
POST /groups/7/carpool/trips
Content-Type: application/json
X-User-Id: 1
```

```json
{ "tripDate": "2026-11-17", "description": "Standalone trip example" }
```

Expected `201` response: `{"id":42}`. This is a TRIP ID. The new trip initially has no passengers and is unlocked. No `routeId` is required.

### Record current-user usage on an unlocked trip

```http
PUT /groups/7/carpool/trips/42/usage/me
Content-Type: application/json
X-User-Id: 1
```

```json
{ "pickupLocationId": 101, "dropoffLocationId": 108 }
```

Expected `200` response:

```json
{
  "userId": 1,
  "userName": "Joy",
  "pickupLocationId": 101,
  "dropoffLocationId": 108,
  "distanceMeters": 5520
}
```

Unlike the entry editor, this endpoint returns usage including mileage. `TripLocked` maps to `409`. The independent DELETE endpoints return `204` with no response body on success:

- `DELETE /groups/7/carpool/trips/42/usage/me`
- `DELETE /groups/7/carpool/trips/42`

The API client handles `204` without parsing JSON. Independent usage changes and trip deletion are blocked when the trip is locked. The sample standalone trip 42 is separate from the integrated trip 41 above.

## 6. Validation and follow-up findings

### Entry path

- Entry create/edit uses strict positive integer location IDs. Numeric strings such as `"101"` are rejected; the frontend already converts selections to numbers.
- Invalid entry payloads, unknown/disconnected locations and identical endpoints are mapped to `422` by the entry route. Pydantic errors can have a list-valued `detail`, while business errors have a string-valued `detail`.
- Missing/inaccessible group, trip or expense maps to `404` in this path. Unknown explicit `X-User-Id` maps to `401`.
- Database errors caught by the entry handler map to `503`; this is not a universal promise for every endpoint. Avoid automatically repeating an uncertain save.
- The frontend displays backend string-valued error details. Validation-error arrays currently fall back to a generic message; check this during the later invalid-data/UI work.

### Independent usage path requires follow-up

`trip_service.upsert_usage()` catches `RuntimeError` and `ValueError`, while `service.plan_route()` raises `LocationNotFound`, `InvalidRoute` and `NoRouteFound` as direct subclasses of `Exception`. `trip_router.put_usage()` does not explicitly handle those route-planning exceptions either. Therefore an invalid-location, identical-location or disconnected-path request may produce an unhandled server error on `/usage/me`, rather than the intended `422` business response. Verify error handling for these cases when changing the standalone endpoint.

`UsageUpsert` also uses non-strict Pydantic integers, unlike the strict entry model. The wire contract should still require integer JSON values. Test coercion and rejection separately before claiming both paths enforce identical validation.

## 7. Source traceability

Repository-relative files reviewed:

- `frontend/src/api/client.ts`: origin, headers, error and 204 handling.
- `frontend/src/api/carpool.ts`: location/route/trip types and standalone API wrappers.
- `frontend/src/features/carpool/CarpoolExpenseForm.tsx`: actual Custom split requests, ID conversion, preview and passenger mileage display.
- `backend/app/main.py`: registration of the route, trip and entry routers.
- `backend/app/auth.py`: simulated current-user identity.
- `backend/app/carpool/entry.py`: strict entry schemas, create/edit responses, server-side mileage and share refresh.
- `backend/app/carpool/expense_models.py`: amount/payer bounds, description validation and forbidden extra fields.
- `backend/app/carpool/expense_router.py`: entry error mapping helper.
- `backend/app/carpool/trip_models.py`: trip/usage request and response aliases.
- `backend/app/carpool/trip_router.py`: standalone endpoints and status codes.
- `backend/app/carpool/trip_service.py`, `trip_repository.py`: permissions, locking, persisted usage and readback.
- `backend/app/carpool/router.py`, `models.py`, `service.py`: preview contract, zero-based positions and shortest-path distance source.
- `backend/app/expenses/dates.py`: entry date validation.
- `backend/migrations/0009_seed_sydney_carpool_map.sql`: named location/distance example.
