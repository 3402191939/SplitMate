# Known issues

Things you'll likely notice and wonder "is this broken?" about. It isn't
-- here's what's going on.

## `npm audit` reports Vite/esbuild/Vitest advisories

Run `npm audit` inside `frontend/` (or `make sh-web` then `npm audit`) and
you'll see several advisories, at severities up to critical, against
`esbuild`, `vite`, `vite-node` and `vitest`. They're real, and accepting
them is a deliberate, known trade-off, not an oversight -- all of them
trace back to the same root cause and the same decision:

- **`esbuild` (moderate, GHSA-67mh-4wv8-2f99):** esbuild's development
  server (which Vite uses internally) will respond to a request from any
  website a browser tab happens to have open, not just requests from your
  own frontend. A malicious page, if you visited it in the same browser
  while `vite` was running, could read responses from your dev server.
- **`vitest` (critical, GHSA-9crc-q9x8-hgqq and GHSA-5xrq-8626-4rwp):**
  remote code execution or arbitrary file reads, but only **when Vitest's
  API or UI server is listening** -- something you get by passing `--api`
  or `--ui` to the `vitest` command. The project's `npm test` and `make
  test` never pass those flags (see `frontend/package.json`), so the default test commands leave that server off. Don't add `--ui` to a script without
  understanding this first.

**Who any of this affects:** development only -- `make dev` / `npm run
dev` / `make test`. None of it has any bearing on anything you'd deploy;
there's no production build involved in any of these dev-only servers.

**What it takes:** for the esbuild one, having the dev server running
*and* visiting a malicious page in the same browser at the same time. For
the Vitest ones, having deliberately started Vitest with `--api`/`--ui`,
which nothing here does by default.

## Reading `npm audit` output

`npm audit` walks your installed dependency tree and flags known
vulnerabilities from a public database, by package name and version
range. Each entry names the vulnerable package, the range of versions
affected, and the dependency chain that pulled it in (so you can tell
whether it's something you depend on directly or something several layers
down that a tool you use depends on) -- that chain, and the advisory's own
description of *what* the vulnerability requires to be exploitable (as
above), is what tells you whether it's the kind of thing to fix now, plan
around, or -- as here -- accept and document.
