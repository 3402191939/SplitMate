# Resolved 2026-09-06 for linux/arm64. Refresh with:
#   docker pull node:20.18.1-bookworm-slim --platform linux/arm64
#   docker inspect node:20.18.1-bookworm-slim --format '{{index .RepoDigests 0}}'
FROM node:20.18.1-bookworm-slim@sha256:b2c8e0eb8a6aeeae33b2711f8f516003e27ee45804e270468d937b3214f2f0cc

WORKDIR /app

# node_modules is overlaid by a named volume in docker-compose.yml, for the
# same reason as the backend's .venv: keep it off the bind-mounted,
# cross-platform-slow source directory.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .

EXPOSE 5173

CMD ["npm", "run", "dev"]
