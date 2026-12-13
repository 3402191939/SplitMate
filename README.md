# SplitMate

SplitMate is a web app for sharing group expenses and allocating carpool costs
by passenger mileage. Use it to track shared payments, see group balances and
review how carpool costs are distributed.

- Create groups and manage members.
- Record, edit and delete expenses and see the running net balance by member.
- Split ordinary expenses evenly across group members.
- Record carpool expenses, preview routes and register passenger pickup and
  drop-off stops. SplitMate recalculates shares from passenger mileage.
- Review carpool credits and the fairness report by period.

## Run locally

Install Docker Desktop or Docker Engine with the Compose plugin. The commands
also use Make. On Windows, run them from a project directory inside WSL2.

```bash
cp .env.example .env
docker compose up -d --build
make migrate
make seed
```

Open [SplitMate](http://localhost:5173) or the
[interactive API documentation](http://localhost:8000/docs). The project uses
seeded demo users selected through the interface and the `X-User-Id` header.
Keep this setup local.

## Try the app

1. Select a demo user, create a group, then add a second user from the group page.
2. Open the group and select **add**. Enter an expense, choose the payer,
   and save. Check the expense history and the net balances.
3. To try mileage allocation, choose **Custom split**. Use
   **Central Station** and **Kensington (High Street)** to preview a sample route.
   Save, switch to the second user and use the carpool expense's edit action
   to register their stops. Open **Report** to review the allocation.

## Development commands

| Command | Purpose |
| --- | --- |
| `make check` | Check local prerequisites |
| `make migrate` | Apply pending PostgreSQL migrations |
| `make seed` | Load sample users and notes |
| `make test` | Run pytest and Vitest suites |
| `make lint` | Run Ruff, the SQL safety check and Biome |
| `make coverage` | Generate backend and frontend coverage reports |
| `docker compose down` | Stop the stack while keeping local data |

The frontend uses React, TypeScript and Vite. The backend uses FastAPI and
psycopg with parameterized SQL. PostgreSQL stores groups, expenses and carpool
data. GitLab CI runs lint, builds and tests.

- [Architecture](docs/architecture.md)
- [Trip and usage API](docs/trip-usage-api.md)
- [Mileage allocation](docs/mileage-allocation.md)
- [Fairness report](docs/fairness-report.md)
- [Contributing](CONTRIBUTING.md)

The sample Sydney road distances are based on data from
[OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under
ODbL 1.0 and were calculated with OSRM.
