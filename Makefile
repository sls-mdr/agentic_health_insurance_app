COMPOSE = docker compose -f infra/compose/docker-compose.yml --env-file .env

.PHONY: up down logs test test-int e2e lint reset-demo demo-check worker-stop worker-start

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
	$(COMPOSE) stop outbox-worker service-worker
	$(COMPOSE) run --rm --build -e APP_PROFILE=demo migration python infra/seed/reset_demo.py
	$(COMPOSE) up -d --no-deps outbox-worker service-worker
demo-check:
	uv run pytest -m integration -q tests/integration/test_service_cockpit_happy_path.py
worker-stop:
	$(COMPOSE) stop service-worker
worker-start:
	$(COMPOSE) up -d --no-deps service-worker
