.PHONY: up down backend frontend migrate test lint ingest train simulate

up:
	docker-compose -f docker/docker-compose.yml up -d

down:
	docker-compose -f docker/docker-compose.yml down

backend:
	cd backend && uvicorn main:app --reload --port 8000

frontend:
	cd frontend && npm run dev

migrate:
	cd backend && alembic upgrade head

test:
	cd backend && pytest tests/ -v
	cd frontend && npx vitest run

lint:
	cd backend && ruff check .
	cd frontend && npx tsc --noEmit

ingest:
	cd backend && python -m pipelines.ingest.m5_loader

train:
	cd backend && python -m models.lightgbm_global

simulate:
	cd backend && python -m experiments.simulate_drift
