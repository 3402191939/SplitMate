# Mileage allocation and credits

Trip expenses use the saved `carpool_passenger_usage.distance_meters` to calculate each share.
Trips do not require a route ID. Each passenger may have a different shortest path;
this feature does not assume a single directed vehicle route.

## API contract

- `POST /groups/{groupId}/carpool/trips/{tripId}/expenses`: body contains only
  `description`, integer `amountCents`, and integer `payerId`. Returns `{id}` (201).
- `GET` at the same path: saved expenses with payer, trip date and persisted splits.
- `DELETE` at the same path plus `/{expenseId}`: 204.
- `GET /groups/{groupId}/carpool/credits`: `{groupId, members}`. Each member has
  `userId`, `name`, `paidCents`, `shareCents`, `creditCents`, ordered by user ID.

A caller must be a current group member. New expenses require current-member
passengers and a payer among those passengers. Date comes from the trip. The
server derives every share. Missing or inaccessible resources return 404;
invalid payloads return 422. Editing a linked expense through ordinary editing
returns 409; use the Custom editor to update your own stops. Failed storage operations return 503
and should be followed by a read, not an automatic retry of the payment.

## Allocation and lifecycle

For each passenger, take the quotient and remainder of
`amountCents * distanceMeters / totalPassengerDistance`. Distribute remaining
cents by descending remainder, then ascending user ID. Zero-cent shares are
valid; the sum of persisted shares equals the total exactly. Percentages shown
in the UI are rounded explanations, not inputs to allocation.

Each trip has exactly one linked expense, enforced by migration 0014's unique
constraint on `carpool_trip_expenses.trip_id`. Each passenger has exactly one
saved usage row per trip, enforced by `(trip_id, user_id)`; Edit replaces it.
Creation and Edit lock the trip and write usage/splits in one transaction.
Deleting the expense, through either deletion endpoint, deletes the trip and
cascades to all passenger usage records. All changes commit or roll back together.

Credits are cumulative carpool paid minus carpool share, across all trips in the
group. Positive means is owed, negative means owes. This is not a cash transfer.
Ordinary expenses are excluded from credits, but the original group balance
continues to include both ordinary and carpool expenses. Current zero-activity
members and former members with historical usage or linked expenses are returned.
Payments and shares are aggregated separately to avoid multiplying a payment
by the number of passengers.

## Verification

Run `make migrate`, `make lint`, `make test`, then
`docker compose run --rm frontend npm run build` from the project directory.
Backend integration tests require the project's PostgreSQL test setup.

Manual checks:
1. Open a group, click Add expense, and choose Custom split.
2. Enter a title, date, amount and your pickup/drop-off; Save expense creates a
   new trip and its single expense together.
3. Switch the page user and Edit that same expense to supplement that user's
   own stops. Title, date, amount and payer are read-only. Verify shares/credits refresh.
4. Edit the same user's stops again. Their mileage must be replaced, never duplicated.
5. Delete the expense. Verify expense, splits, trip, link and passenger records
   disappear; the deleted trip must not be available for reuse.
6. Add an ordinary Equal split expense: group totals change, carpool credits do not.
7. Switch groups/users and confirm no previous-group credit remains on screen.
8. Simulate a failed save response: no automatic second POST; refresh records before retrying.

The API test fixture uses 10:6:4 km and 3000 cents paid by Joy (shares 1500/900/600).
A second trip uses Joy/Sam 10:6 km with 3200 cents paid by Sam (shares 2000/1200).
Cumulative credits: Joy -500, Sam +1100, Alex -600 cents, total zero. Actual map
routes need not have these distances; this is an isolated algorithm/API fixture.

## Integrated Custom-mode entry

The Add expense dialog now offers Equal split or Custom split. Custom split opens
the carpool fields in that dialog instead of requiring the separate trip panel.
Creating a Custom expense always creates a new trip with the current user's
pickup and drop-off. Amounts remain AUD; the server calculates metres and shares.
The current user is the initial passenger and payer. Existing trips can only be
opened through Edit on their expense; no trip selector is offered during creation.

- `POST /groups/{groupId}/carpool/entries`: body contains `description`,
  `expenseDate`, `amountCents`, `payerId`, `pickupLocationId`, `dropoffLocationId`.
  Returns `{id, tripId}` (201); a client-supplied `tripId` is rejected.
- `PUT /groups/{groupId}/carpool/entries/{expenseId}`: body contains **only**
  `pickupLocationId` and `dropoffLocationId`. Returns `{id, tripId}`. Trip identity
  and amount come from the stored expense link; actor identity comes from auth.
  Metadata, another passenger ID, trip ID and distances cannot be supplied.
- Group expense history adds nullable `tripId`. Linked entries open the Custom
  carpool editor; ordinary expenses use the ordinary editor.

Switch the page user, reopen the same expense with Edit, and save that user's
stops to add a passenger. Existing stops for that user are prefilled. Saving
atomically replaces their usage row and recalculates the trip's single expense
from all saved passenger distances. Failures roll back usage and shares together.
The Edit form cannot change another user's stops or the expense metadata.

The legacy usage and ordinary expense-edit endpoints retain their locking rules;
the integrated endpoint is the explicit path for editing Custom carpool entries
after its expense exists. Group balances and carpool credits refresh after a successful save.

The Report tab shows fairness reporting and date-range aggregation. See [fairness-report.md](fairness-report.md) for the API,
aggregation rules and checks.
