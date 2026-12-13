# Resolved 2026-09-06 for linux/arm64. Refresh with:
#   docker pull python:3.12.6-slim-bookworm --platform linux/arm64
#   docker inspect python:3.12.6-slim-bookworm --format '{{index .RepoDigests 0}}'
FROM python:3.12.6-slim-bookworm@sha256:ad48727987b259854d52241fac3bc633574364867b8e20aec305e6e7f4028b26

WORKDIR /app

# The venv lives at /app/.venv, which docker-compose.yml overlays with a
# named volume -- that keeps it out of the bind-mounted source directory,
# so it is never rebuilt on the host's (slower, cross-platform) filesystem.
RUN python -m venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"

# requirements.lock.txt is the full, transitively-resolved dependency set
# (see that file's header) -- --no-deps means pip installs exactly what's
# listed and nothing else, and cannot reach out for a newer version of
# anything, direct or transitive. Copied on its own, before the rest of
# the source, so this layer is only invalidated when a dependency
# actually changes.
COPY requirements.lock.txt ./
RUN pip install --no-cache-dir --no-deps -r requirements.lock.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
