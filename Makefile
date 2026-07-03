.PHONY: up down logs build migrate revision test-backend lint-backend fmt-backend

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f --tail=100

build:
	docker compose build

migrate:
	docker compose exec backend alembic upgrade head

seed:
	docker compose exec backend python -m app.db.seed

revision:
	docker compose exec backend alembic revision --autogenerate -m "$(m)"

test-backend:
	docker compose exec backend pytest

lint-backend:
	docker compose exec backend sh -c "ruff check app tests && mypy app"

fmt-backend:
	docker compose exec backend sh -c "black app tests && ruff check --fix app tests"
