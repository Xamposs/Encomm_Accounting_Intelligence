# ENCOMM Accounting Intelligence — convenience wrapper.
# Requires `make`. On Windows hosts without `make`, use the raw commands in
# README.md (they are the source of truth here too).
#
# Python commands assume apps/api is managed by uv (`uv run` resolves the venv
# and the editable packages/domain + packages/shared dependencies).

.PHONY: help env docker-up docker-down docker-logs api web migrate test lint typecheck build

help:
	@echo "ENCOMM Accounting Intelligence — dev commands:"
	@echo "  make env           copy .env.example -> .env if absent"
	@echo "  make docker-up      docker compose up -d --build (all Phase 1 services)"
	@echo "  make docker-down    docker compose down"
	@echo "  make docker-logs    docker compose logs -f"
	@echo "  make api            run FastAPI locally (uvicorn, with --reload)"
	@echo "  make web            run Next.js dev server locally"
	@echo "  make migrate        apply Alembic migrations to the local DB"
	@echo "  make test           backend pytest suite"
	@echo "  make lint           backend ruff + frontend eslint"
	@echo "  make typecheck      frontend tsc --noEmit"

env:
	@if [ ! -f .env ]; then cp .env.example .env; echo ".env created from template"; else echo ".env already exists"; fi

docker-up: env
	docker compose up -d --build

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f

infra: env ## start only database/redis/minio (local backend development)
	docker compose up -d db redis minio

api:
	cd apps/api && uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

web: 
	npm run dev:web

migrate:
	cd apps/api && uv run alembic upgrade head

test:
	cd apps/api && uv run --extra dev pytest -q

lint:
	cd apps/api && uv run --extra dev ruff check app tests
	npm run lint:web

typecheck:
	npm run typecheck:web

build: typecheck
	npm run build:web