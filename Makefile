COMPOSE = docker compose -f infra/compose/docker-compose.yml --env-file .env

.PHONY: up down logs test test-int e2e lint reset-demo demo-check worker-stop worker-start \
	kafka-pause kafka-resume kafka-lag kafka-replay db-demo \
	knowledge-check knowledge-update knowledge-ingest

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
# pauses Kafka for a few seconds: never run it during a presentation
demo-check:
	uv run pytest -m integration -q tests/integration/test_service_cockpit_happy_path.py \
		tests/integration/test_outbox_delivery.py tests/integration/test_master_data_tx.py
worker-stop:
	$(COMPOSE) stop service-worker
worker-start:
	$(COMPOSE) up -d --no-deps service-worker
kafka-pause:
	$(COMPOSE) pause kafka
kafka-resume:
	$(COMPOSE) unpause kafka
kafka-lag:
	$(COMPOSE) exec kafka /opt/kafka/bin/kafka-consumer-groups.sh \
		--bootstrap-server localhost:9092 --describe --group service-cockpit
# a new consumer group reads domain-events from the start; ends after 8 s without new events
kafka-replay:
	-@$(COMPOSE) exec kafka /opt/kafka/bin/kafka-console-consumer.sh \
		--bootstrap-server localhost:9092 --topic domain-events --from-beginning \
		--group replay-demo-$$(date +%s) --timeout-ms 8000 \
		--property print.key=true --property print.headers=true
# lists all tables and runs the SELECT from docs/postgres/demo.sql; read-only session
db-demo:
	@$(COMPOSE) exec -T -e PGOPTIONS='-c default_transaction_read_only=on' postgres \
		psql -X -e -U kk -d kk -v ON_ERROR_STOP=1 -P pager=off < docs/postgres/demo.sql
# compares knowledge/ with the live law and BMG pages, leaflet review dates and testsets
knowledge-check:
	uv run python scripts/check_knowledge.py
# writes the changed texts, then embeds only the changed chunks; review the git diff
knowledge-update:
	-uv run python scripts/check_knowledge.py --update
	$(MAKE) knowledge-ingest
knowledge-ingest:
	$(COMPOSE) run --rm --build migration python infra/seed/ingest_knowledge.py
