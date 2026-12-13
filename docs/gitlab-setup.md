# GitLab setup

## Pipeline checks

Feature-branch pushes without an open merge request run lint and build jobs.
Merge requests also check migration history. Merge requests and pushes to the
default branch run both test suites. When a
merge request is open, the workflow skips the duplicate branch-push pipeline
and runs the full merge request pipeline before merge:

| Stage | Job | Checks |
| --- | --- | --- |
| lint | `backend-lint` | Ruff lint/format and the SQL safety check |
| lint | `migration-check` | Migration history and branch freshness on merge requests |
| lint | `frontend-lint` | Biome lint, formatting and import organisation |
| build | `frontend-build` | TypeScript type checking and Vite production build |
| build | `docker-image-build: [backend]` | Builds `backend/Dockerfile` with locked dependencies |
| build | `docker-image-build: [frontend]` | Builds `frontend/Dockerfile` with `npm ci` |
| test | `backend-test` | All backend tests, with PostgreSQL and a coverage report |
| test | `frontend-test` | All frontend tests |

Group-management tests are included in `backend-test`. The frontend source build and container build
check different things: the current frontend Dockerfile installs dependencies
and starts Vite's development server, so building it alone does not check types
or produce the production bundle.

Image jobs use the version-and-digest-pinned
[rootless BuildKit method](https://docs.gitlab.com/ci/docker/using_buildkit/#buildkit-rootless).
They export an OCI image archive inside the temporary job container, without
publishing it or starting the application. Each matrix job has its own archive;
the archive is discarded with the job. No registry credentials are required for
public base images.

These jobs require a Docker-executor runner that permits rootless user namespaces
and mounts. Check these capabilities when configuring a self-hosted runner. An `unshare: Operation not permitted` or
mount-permission error indicates a runner restriction, not a Dockerfile failure.
Ask the runner administrator for a compatible runner rather than exposing a
host Docker socket or changing runner security settings in this project.

For local image checks, run `docker compose build backend frontend`. This uses
the same Dockerfiles through the local Docker daemon; it does not validate the
remote runner's rootless permissions. Backend static type checking and deployed
application smoke tests are not part of these jobs.

## Repository settings

1. Protect the default branch and require changes to go through merge requests.
2. Enable **Pipelines must succeed** in **Settings → Merge requests**. Configure
   an approval rule if your team requires a review.
3. Check **Settings → CI/CD → Runners** for available runners. Add matching
   job tags in `.gitlab-ci.yml` if the project uses tagged runners.
