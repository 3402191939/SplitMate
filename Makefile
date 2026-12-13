.PHONY: check dev rebuild migrate seed test test-backend test-frontend lint lint-backend lint-frontend coverage coverage-backend coverage-frontend sh-api sh-web

check:
	@sh scripts/check.sh

dev:
	docker compose up

rebuild:
	@echo "Removing the backend .venv and frontend node_modules volumes (Postgres data is untouched), rebuilding both images, and bringing the stack back up..."
	docker compose rm -sf backend frontend
	docker volume rm -f $$(docker volume ls -q --filter label=com.docker.compose.volume=backend-venv) 2>/dev/null || true
	docker volume rm -f $$(docker volume ls -q --filter label=com.docker.compose.volume=frontend-node-modules) 2>/dev/null || true
	docker compose build backend frontend
	docker compose up -d

migrate:
	docker compose up -d postgres
	docker compose run --rm backend python scripts/migrate.py

seed:
	docker compose up -d postgres
	docker compose run --rm backend python scripts/seed.py

test: test-backend test-frontend

test-backend:
	docker compose up -d postgres
	docker compose run --rm backend pytest

test-frontend:
	docker compose run --rm frontend npm run test -- run

lint: lint-backend lint-frontend

lint-backend:
	docker compose run --rm backend ruff check .
	docker compose run --rm backend ruff format --check .
	docker compose run --rm backend python scripts/check_sql_safety.py app scripts

lint-frontend:
	docker compose run --rm frontend npx biome check .

coverage: coverage-backend coverage-frontend

coverage-backend:
	docker compose up -d postgres
	docker compose run --rm backend pytest --cov=app --cov-report=term-missing --cov-report=html

coverage-frontend:
	docker compose run --rm frontend npm run coverage

sh-api:
	docker compose exec backend bash

sh-web:
	docker compose exec frontend sh
