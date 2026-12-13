# Architecture

SplitMate has a React and TypeScript frontend, a FastAPI backend and a
PostgreSQL database.

```mermaid
flowchart TB
    Browser["React frontend"] -->|"HTTP and JSON"| Routes["FastAPI routes"]
    Routes --> Service["Business and allocation logic"]
    Service --> Database[("PostgreSQL via psycopg")]
```

## Backend

Routers validate HTTP input and assemble responses. Service modules hold
domain rules such as route planning, amount validation and mileage allocation.
Repository functions and database-facing handlers run parameterized SQL.
The connection pool is initialized through the application's lifespan hook.

SQL files in `backend/migrations/` are applied in filename order. The migration
runner records applied filenames in PostgreSQL. The carpool seed migration adds
the sample locations and road distances.

For local demonstrations, `get_current_user()` resolves the `X-User-Id` header
and falls back to the first seeded user when the header is absent. Group
operations use the resolved user to enforce ownership and membership rules.

## Frontend

`src/api/client.ts` wraps `fetch()`. Modules in `src/api/` define requests for
groups, expenses, carpooling and users. `useCurrentUser.ts` uses
`useSyncExternalStore` so the user switcher, group views and API client share
the selected demo identity.

## Tests

Backend tests cover domain logic and HTTP endpoints against a separate test
database. Frontend tests cover API client contracts, component behavior and
flows such as expense creation, editing and user switching.

See [Adding a feature](adding-a-feature.md) for the file layout,
[Trip and usage API](trip-usage-api.md) for request examples, and
[Mileage allocation](mileage-allocation.md) for calculation rules.
