"""Appointment lite: a small standalone LangGraph agent shell over packages/appointments.

Runs on SQLite only (no Postgres, no outbox). Exported to the exam repo
(scripts/export_exam.py); it imports nothing from the main repo except
``appointments`` and the settings-free ``observability.tracing``.
"""
