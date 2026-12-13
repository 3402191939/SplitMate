# Fairness report

The group workspace's **Report** tab replaces the old Members' expense-shares
panel. Expenses retains the existing edit/delete workflow. Report is read-only;
it does not change expense shares or settle credits.

## Data and date rules

Reports include only saved carpool trip expenses in the selected group. Ordinary
Equal split expenses are excluded. The date is `carpool_trips.trip_date` rather
than the expense creation timestamp. Start and end dates are inclusive; either
bound can be omitted, and omitting both reports all dates.

Each row contains the member's number of trips, total saved passenger metres,
payments, persisted expense shares and credit (`paid - share`). A positive credit
is owed to the member; a negative credit is what the member owes. Current members
with zero activity remain in the API response; former members with activity in
the selected period are retained and labelled. The UI shows an empty message
instead of a zero table when no saved carpool trips match.

Group trip count counts trips once. Total passenger distance sums each saved
`(trip_id, user_id)` record once, so a trip's passenger kilometres can exceed its
point-to-point distance. Payments, usage and shares are aggregated independently
to prevent multiplication by joins. Reports read the stored integer-cent shares;
they do not recalculate historical shares from rounded percentages or displayed km.

## API

`GET /groups/{groupId}/carpool/fairness-report?startDate=2026-10-28&endDate=2026-10-29`

The response contains `groupId`, nullable `startDate`/`endDate`, `tripCount`,
`totalDistanceMeters`, `totalPaidCents` and `members`. Each member has `userId`,
`name`, `tripCount`, `distanceMeters`, `paidCents`, `shareCents`, `creditCents`
and `isCurrentMember`.

Only current group members may read the report. Missing/inaccessible groups
return 404, invalid dates or a reversed range return 422, and database read
failures return 503. Group and user changes discard stale frontend responses.
Selecting a valid date automatically reloads the report; either field can be
cleared, and clearing both restores all dates. Successful ledger changes reload
the same selected date range.

## Checks

- Backend tests use two trips: Joy/Sam/Alex 10:6:4 km with 3000 cents paid by Joy,
  then Joy/Sam 10:6 km with 3200 cents paid by Sam. All-date totals are 2 trips,
  36 passenger km and 6200 cents. Credits are -500/+1100/-600 cents.
- Tests cover inclusive/open/empty ranges, ordinary-expense exclusion, group
  permissions, former members, and report changes after expense/trip deletion.
- Frontend tests cover display, automatic date filtering/validation/clearing, empty/error/retry
  states, stale responses, identity changes and refreshing the same range.
- No migration or additional dependency is needed for reporting.
