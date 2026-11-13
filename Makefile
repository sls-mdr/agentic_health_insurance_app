COMPOSE = docker compose -f infra/compose/docker-compose.yml --env-file .env

.PHONY: up down logs test test-int e2e lint reset-demo

up:
	$(COMPOSE) up -d --build --wait
down:
	$(COMPOSE) down
logs:
	$(COMPOSE) logs -f
test:
	uv run pytest
test-int:
	uv run pytest -m integration
e2e:
	uv run pytest -m e2e
lint:
	uv run ruff check .
reset-demo:
	$(COMPOSE) run --rm --build -e APP_PROFILE=demo migration python infra/seed/reset_demo.py
