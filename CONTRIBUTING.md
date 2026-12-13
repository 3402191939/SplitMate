# Contributing

How to pick up a piece of work, get it into the codebase, and get it
reviewed. See [`docs/conventions.md`](docs/conventions.md) for the naming
and SQL rules referenced below, and [`docs/gitlab-setup.md`](docs/gitlab-setup.md)
if your team hasn't set up branch protection and approvals yet.

## 1. Pick up an issue

Find (or create) an issue for the work -- use the "User story" issue
template so it has acceptance criteria and a definition of done. Assign
it to yourself, and move it to "in progress" on your board if your team
uses one.

## 2. Branch

```bash
git checkout main
git pull
git checkout -b 14-add-note-search
```

Branch name: `<issue-number>-short-description` (see
[conventions.md](docs/conventions.md#branch-naming)).

## 3. Do the work

If you're adding a feature, [`docs/adding-a-feature.md`](docs/adding-a-feature.md)
lists every file the Notes example touches, in order -- copy that
pattern. Commit as you go, with short imperative commit messages.

Before you push:

```bash
make lint
make test
```

Both need to pass -- the pipeline will run them anyway, but it's faster to
find out now.

If your work needs a new package, don't just `pip install` or `npm
install` it inside the running container and move on -- see ["It worked
yesterday and now the import fails"](docs/conventions.md#it-worked-yesterday-and-now-the-import-fails)
in conventions.md for why that disappears on the next rebuild, and the
correct procedure.

## 4. Push and open a merge request

```bash
git push -u origin 14-add-note-search
```

Open a merge request in GitLab from the pushed branch. The merge request
template will prompt you for a summary, the linked issue, what you tested,
and a reviewer checklist -- fill it in, don't leave it blank.

If it's not finished yet, mark it as a **draft** -- reviewing something
small and early beats reviewing something large and late.

## 5. Get it reviewed

Ask a teammate to review. They'll check the reviewer checklist in the
merge request template, including that any new SQL is parameterised.
Address their comments (new commits on the same branch are fine, no need
to force-push unless you're tidying up).

Once the pipeline is green and you have the required approval (see
[gitlab-setup.md](docs/gitlab-setup.md)), merge it -- GitLab will let you
delete the source branch at the same time, which you should.

## 6. Close the loop

Close the issue (or let GitLab do it automatically, if your merge request
description says "Closes #14").
