# Adding a feature

The Notes module shows how to wire a feature through the database, API, UI
and tests. See [Architecture](architecture.md) for the module boundaries.

## Backend, in order

1. **`backend/migrations/000N_<description>.sql`** -- create the table.
   Give it a `user_id` foreign key from the start (see
   [conventions.md](conventions.md)), and pick the next migration number.
   Compare with
   [`0002_create_notes.sql`](../backend/migrations/0002_create_notes.sql).

2. **`app/<feature>/repository.py`** -- one function per operation
   (list, get, create, update, delete), each taking a connection and
   using parameterised SQL exclusively. Map rows to a plain
   `@dataclass`. See
   [`app/notes/repository.py`](../backend/app/notes/repository.py).

3. **`app/<feature>/service.py`** -- the business rules. Import neither
   FastAPI nor psycopg here -- functions that need the database take a
   plain `conn` argument and forward it to the repository; functions that
   are pure validation (like `normalise_input()`) take no database
   argument at all, so they can be unit tested with nothing running. See
   [`app/notes/service.py`](../backend/app/notes/service.py).

4. **`app/<feature>/models.py`** -- Pydantic request/response models
   (`<Feature>Create`, `<Feature>Update`, `<Feature>Read`). See
   [`app/notes/models.py`](../backend/app/notes/models.py).

5. **`app/<feature>/router.py`** -- a FastAPI `APIRouter` with one route
   per operation, each depending on `get_conn` and `get_current_user`,
   calling into the service layer and translating its results (or
   exceptions) into HTTP responses. See
   [`app/notes/router.py`](../backend/app/notes/router.py).

6. **`app/main.py`** -- one line: `app.include_router(<feature>_router)`.

7. **`tests/test_<feature>_service.py`** -- unit tests for the business
   rules, no database, no FastAPI. See
   [`tests/test_notes_service.py`](../backend/tests/test_notes_service.py).

8. **`tests/test_<feature>_api.py`** -- integration tests through httpx
   against the test database, using the `client`, `db_conn` and
   `seeded_user` fixtures in `tests/conftest.py`. See
   [`tests/test_notes_api.py`](../backend/tests/test_notes_api.py).

9. **`backend/scripts/seed.py`** -- optionally, add a `seed_<feature>()`
   function so the feature has sample data on a fresh `make seed`.

## Frontend, in order

1. **`src/api/<feature>.ts`** -- one function per operation you need,
   built on `apiFetch()` from `src/api/client.ts`, plus a TypeScript
   interface for the shape of the entity. See
   [`src/api/notes.ts`](../frontend/src/api/notes.ts).

2. **`src/pages/<Feature>Page.tsx`** (or a component, if it's not a
   whole page) -- fetch on mount with `useEffect`, hold state with
   `useState`, no state management library. See
   [`src/pages/NotesPage.tsx`](../frontend/src/pages/NotesPage.tsx).

3. **`src/App.tsx`** -- render the new page or component.

4. **`tests/<Feature>Page.test.tsx`** -- mock the API module with
   `vi.mock()`, render with `@testing-library/react`, assert on what a
   user would see. See
   [`tests/NotesPage.test.tsx`](../frontend/tests/NotesPage.test.tsx).

## A fifth kind of frontend test: interaction between components

Everything above tests one component at a time, with its neighbours
mocked away. That misses bugs that only show up when two components are
mounted *together* -- which is exactly what happened here: an earlier
version of `useCurrentUser` gave the user switcher and the Notes page
each their own independent copy of "who is the current user", so
switching users in the header silently never reached the page reading
it. No single-component test noticed, because none of them rendered the
switcher and the page at the same time.

[`tests/UserSwitchingNotes.test.tsx`](../frontend/tests/UserSwitchingNotes.test.tsx)
is that test: it mounts `UserSwitcher` and `NotesPage` together, switches
the selected user, and asserts the notes shown change to match. Reach for
this pattern whenever a bug (or a feature) depends on two components
agreeing about something between them -- shared state, a value one
passes to the other, an event one triggers that the other should react
to. A test that only ever renders one component at a time cannot catch
that class of bug, no matter how thorough it is about the component it
does render.

## That's it

Nine backend files, four frontend files, and the feature is wired end to
end -- routed, tested at two levels, and visible in the browser. If your
new feature is growing well past this, that's a sign it wants to be more
than one entity.
