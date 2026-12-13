# Conventions

## Branch naming

`<issue-number>-short-description`, all lowercase, words separated by
hyphens. For example: `14-add-note-search`. If there's no issue yet,
create one first -- see [CONTRIBUTING.md](../CONTRIBUTING.md).

## Commit messages

Short imperative summary line (under about 65 characters), blank line,
then whatever detail is useful. "Add note search endpoint", not "added"
or "adding". Reference the issue if it isn't already obvious from the
merge request.

## When to open a merge request

Open it as soon as you have something to show, even if it's not
finished -- mark it as a draft. Reviewing small, early, incremental
changes is far easier than reviewing one enormous one at the end.
Squeeze one concern per merge request: one feature, one bug fix, one
migration.

## Migrations: one per merge request

This is the single convention most worth taking seriously. Six people
generating migrations on separate branches, each numbering their file
independently, is the most reliable way for a team to produce an
unmergeable mess -- two branches both add `0007_*.sql`, both pass CI in
isolation, and whichever merges second silently overwrites the numbering
of the first, or fails outright.

The rule: **one migration file per merge request.** If your branch needs
schema changes for two unrelated things, that is a sign it should be two
merge requests.

When your branch's migration number collides with one merged after you
branched (which it will, sooner or later, with six people working in
parallel):

```bash
# You're on branch 14-add-search, with backend/migrations/0007_add_search_index.sql,
# and someone else's 0007_add_user_roles.sql just merged to main.

git fetch origin
git rebase origin/main
# Rebase stops and tells you 0007_add_search_index.sql already exists.

git mv backend/migrations/0007_add_search_index.sql \
       backend/migrations/0008_add_search_index.sql
git add backend/migrations
git rebase --continue
```

Then re-run `make migrate` locally to confirm your renumbered migration
still applies cleanly on top of the one that just merged, and push.

**Never edit a migration that has already been merged to the default
branch.** Someone else may have already applied it to their own database;
editing it after the fact means their schema and yours have silently
diverged, and the migration runner has no way to detect that. If a merged
migration turns out to be wrong, write a new migration that corrects it
(`ALTER TABLE ... `, or drop and recreate the column, whatever fixes the
mistake) -- never go back and change the old file.

## SQL: parameterised queries only

There is no ORM in this stack, which means it is entirely possible to
build a query by gluing a string together -- and that is exactly how SQL
injection gets in. Every query in this codebase passes values as a
separate argument to `execute()`, never inlined into the SQL string.

Wrong -- builds the query out of the value, so a title like
`'; DROP TABLE notes; --` becomes part of the SQL Postgres executes:

```python
conn.execute(f"SELECT * FROM notes WHERE title = '{title}'")
conn.execute("SELECT * FROM notes WHERE title = '%s'" % (title,))
conn.execute("SELECT * FROM notes WHERE title = '" + title + "'")
```

Right -- the value is sent to Postgres separately from the SQL, so it can
never be interpreted as SQL, whatever it contains:

```python
conn.execute("SELECT * FROM notes WHERE title = %s", (title,))
```

`backend/scripts/check_sql_safety.py` runs in the lint stage of the
pipeline and greps for the wrong versions above. It is a blunt, line-based
check, not a real SQL parser, so it will occasionally flag something that
is actually safe -- for example, a column list built from a Python
constant rather than from user input. When that happens, add a comment
containing `sql-safety: allow` to that line, and say why in your merge
request; a human reviewer should still take a second look at anything
that needed the escape hatch.

## "It worked yesterday and now the import fails"

That sentence is the symptom of a specific, common mistake: someone ran
`pip install <package>` or `npm install <package>` **inside a running
container**, it worked for them for the rest of the session, and then
either they rebuilt the image, or a teammate pulled the change and ran
`make dev` fresh -- and the import fails for everyone else, or for the
same person the next day.

Here's why. The backend's dependencies come from
`backend/requirements.lock.txt`, and the frontend's from
`frontend/package-lock.json` -- `backend/Dockerfile` and
`frontend/Dockerfile` both build the dependency layer **only** from those
files (`pip install --no-deps` and `npm ci` respectively), never by
resolving anything fresh. Installing a package by hand inside a running
container adds it to that
container's filesystem, and nowhere else -- not to the lock file, not to
the image, not to the git history. The container's filesystem for
`node_modules`/`.venv` lives in a named Docker volume specifically so it
survives a `docker compose down` (see the README and
[architecture.md](architecture.md)) -- which is exactly what makes this
failure mode sneaky: the package keeps working across ordinary restarts,
right up until something rebuilds the image or recreates the volume, at
which point it's gone, because it was never actually part of what gets
built or committed.

The correct procedure, whenever your code needs a new package:

1. Add it to `backend/requirements.txt` (or `requirements-dev.txt`) or
   `frontend/package.json`, with an exact pinned version.
2. Regenerate the lock file:
   - Backend: `docker compose build backend --no-cache && docker compose run --rm backend pip freeze | sort > backend/requirements.lock.txt`
     (see the header of `backend/requirements.lock.txt` for the full
     command).
   - Frontend: `docker compose run --rm frontend npm install <package>@<exact-version>`
     regenerates `package-lock.json` for you -- commit the updated file.
3. Rebuild: `docker compose build`.
4. Run `make test` and `make lint` to confirm the new package actually
   works from a clean build, not just in the container you happened to
   install it into.
5. Commit the lock file **alongside** the code that needs it, in the same
   merge request -- not as an afterthought. A merge request that adds an
   import without the matching lock file change is the exact failure this
   section describes, just not yet noticed.

See also [CONTRIBUTING.md](../CONTRIBUTING.md).

## "I added the dependency to the lock file, rebuilt the image, and the container still has the old version"

This is the opposite failure to the one above, and it trips up people who
*did* follow the correct procedure: the lock file is updated and
committed, `docker compose build` ran without error, and the new package
is still missing (or the new version still isn't there) when the
container starts.

The cause is the same named volume mentioned above, from the other
direction. `backend-venv` and `frontend-node-modules` exist so your
dependencies survive a `docker compose down` -- but that means they also
survive a rebuild. Once one of those volumes has been populated, Docker
does not re-seed it from a newly built image; the volume's existing
contents keep shadowing whatever the image now has at that path,
silently, indefinitely. Rebuilding the image updates the image -- it does
not touch the volume that's actually mounted over `.venv` or
`node_modules` at runtime.

The fix is `make rebuild`: it removes only the `backend-venv` and
`frontend-node-modules` volumes, rebuilds both images, and brings the
stack back up, so the volumes are re-created empty and get seeded fresh
from the new image. `docker compose down -v` would also work, in the
sense that it removes those volumes too -- but it removes *every* volume
for the project, including `pgdata`, which deletes your Postgres
database. `make rebuild` exists specifically so you don't have to make
that trade.

## Migration files themselves

`backend/migrations/000N_description.sql`, numbered sequentially, one
statement block per file, no downgrades. See
[`backend/scripts/migrate.py`](../backend/scripts/migrate.py) for how they
are applied, and the section above for the one-per-merge-request rule.
