#!/bin/sh
# Checks your machine is set up to run this project. POSIX sh only (no
# bash/GNU/BSD-only flags) so it runs the same on macOS, Linux and WSL.
# Every failure message says what to install or run, not just what's wrong.
fail=0
err() { printf 'FAIL: %s\n' "$1" >&2; fail=1; }
warn() { printf 'WARN: %s\n' "$1" >&2; }

if ! command -v docker >/dev/null 2>&1; then
  err "docker not found on PATH. Install Docker Desktop: https://www.docker.com/products/docker-desktop/"
else
  context=$(docker context show 2>/dev/null || echo default)
  host=$(docker context inspect "$context" --format '{{.Endpoints.docker.Host}}' 2>/dev/null)
  sock=${host#unix://}
  if [ -z "$sock" ] || [ "$sock" = "$host" ]; then
    docker info >/dev/null 2>&1 || err "Cannot reach the Docker daemon (context '$context', endpoint '$host'). Start Docker Desktop / Docker Engine."
  elif [ ! -e "$sock" ]; then
    case "$context" in
      default|desktop-linux) err "Docker context '$context' expects a socket at $sock, which is missing -- the daemon isn't running. Start Docker Desktop." ;;
      *) err "Docker context '$context' points at $sock, which does not exist -- looks like a leftover Colima/Podman context. Run: docker context use default" ;;
    esac
  elif [ ! -r "$sock" ] || [ ! -w "$sock" ]; then
    err "Docker socket $sock exists but can't be opened (context '$context') -- Docker Desktop may be running as a different user."
  else
    docker info >/dev/null 2>&1 || err "Docker socket $sock is reachable but 'docker info' failed. Is Docker Desktop still starting up?"
  fi

  cv=$(docker compose version --short 2>/dev/null)
  major=$(printf '%s' "${cv#v}" | cut -d. -f1)
  case "$major" in
    ''|*[!0-9]*) err "Docker Compose plugin not found or unparsable. Update Docker Desktop, or see https://docs.docker.com/compose/install/" ;;
    *) [ "$major" -ge 2 ] || err "Docker Compose plugin '$cv' is too old (need major version 2+). Update Docker Desktop." ;;
  esac

  [ -f "$HOME/.docker/config.json" ] || warn "Docker CLI doesn't look signed in to Docker Hub -- anonymous pulls are rate-limited, see the README."
fi

if ! command -v git >/dev/null 2>&1; then
  err "git not found on PATH. Install it: https://git-scm.com/downloads"
else
  [ -n "$(git config --get user.name 2>/dev/null)" ] || err 'git user.name not set. Run: git config --global user.name "Your Name"'
  [ -n "$(git config --get user.email 2>/dev/null)" ] || err 'git user.email not set. Run: git config --global user.email "you@example.com"'
fi

[ -f .env ] || err ".env is missing. Run: cp .env.example .env"

case "$(pwd)" in
  /mnt/c/*) warn "This project is under /mnt/c -- move it inside the WSL filesystem (e.g. ~/splitmate), see the README." ;;
esac

[ "$fail" -eq 0 ] && echo "All required checks passed."
exit "$fail"
