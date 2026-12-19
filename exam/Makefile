.PHONY: run test lint travel-smoke appointment-eval llm-critique

# Streamlit UI on http://localhost:8501 (SQLite database in data/app.db, created on first start)
run:
	uv run streamlit run apps/appointment_lite/app.py
# offline suite: no network, no model calls
test:
	uv run pytest -q -m "not e2e and not appointment_eval"
lint:
	uv run ruff check .
# one request per mode against the public Transitous and OSRM services (needs internet)
travel-smoke:
	uv run python scripts/travel_smoke.py
# tool-call evaluation DE/EN against a real model; writes docs/evaluation_report.md
appointment-eval:
	uv run python scripts/eval_appointments.py
# critique by a model of another family; writes docs/llm_critique.md
llm-critique:
	uv run python scripts/llm_critique.py
