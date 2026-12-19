"""SQLAlchemy Core tables for the appointments package.

A dedicated MetaData keeps the package independent from any host declarative Base.
The ``person`` table is only a shell for standalone use; a host app maps its own.
"""

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    MetaData,
    String,
    Table,
    text,
)

appointments_metadata = MetaData()

person = Table(
    "person",
    appointments_metadata,
    Column("id", String, primary_key=True),
    Column("display_name", String, nullable=False),
    Column("has_car", Boolean, nullable=False),
    Column("insurance_number", String, nullable=False),
)

practice = Table(
    "practice",
    appointments_metadata,
    Column("id", String, primary_key=True),
    Column("name", String, nullable=False),
    Column("specialty", String, nullable=False, index=True),
    Column("street", String, nullable=False),
    Column("postal_code", String, nullable=False),
    Column("district", String, nullable=False),
    Column("stop", String, nullable=False),
    Column("lat", Float, nullable=False),
    Column("lon", Float, nullable=False),
    Column("languages", JSON, nullable=False),
    Column("accessible", Boolean, nullable=False),
)

practice_contact = Table(
    "practice_contact",
    appointments_metadata,
    Column("person_id", String, primary_key=True),
    Column("practice_id", String, ForeignKey("practice.id"), primary_key=True),
    Column("last_visit", Date, nullable=False),
)

person_location = Table(
    "person_location",
    appointments_metadata,
    Column("person_id", String, primary_key=True),
    Column("kind", String, primary_key=True),
    Column("label", String, nullable=False),
    Column("street", String, nullable=False),
    Column("postal_code", String, nullable=False),
    Column("district", String, nullable=False),
    Column("lat", Float, nullable=False),
    Column("lon", Float, nullable=False),
    Column("address_ref", String),
    Column("valid_from", Date, nullable=False),
)

appointment_booking = Table(
    "appointment_booking",
    appointments_metadata,
    Column("id", String, primary_key=True),
    Column("person_id", String, nullable=False, index=True),
    Column("slot_id", String, nullable=False),
    Column("practice_id", String, ForeignKey("practice.id"), nullable=False),
    Column("start", DateTime(timezone=True), nullable=False),
    Column("status", String, nullable=False),
    Column("idempotency_key", String, nullable=False, unique=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("cancelled_at", DateTime(timezone=True)),
    Index(
        "uq_booking_active_slot",
        "slot_id",
        unique=True,
        postgresql_where=text("status = 'booked'"),
        sqlite_where=text("status = 'booked'"),
    ),
)

profile_fact = Table(
    "profile_fact",
    appointments_metadata,
    Column("id", String, primary_key=True),
    Column("person_id", String, nullable=False),
    Column("key", String, nullable=False),
    Column("value", String, nullable=False),
    Column("source", String, nullable=False),
    Column("conversation_id", String),
    Column("valid_from", DateTime(timezone=True), nullable=False),
    Column("valid_to", DateTime(timezone=True)),
    Column("idempotency_key", String, nullable=False, unique=True),
    Column("revoke_idempotency_key", String, unique=True),
    Index(
        "uq_profile_fact_current",
        "person_id",
        "key",
        unique=True,
        postgresql_where=text("valid_to IS NULL"),
        sqlite_where=text("valid_to IS NULL"),
    ),
)

profile_fact_consent = Table(
    "profile_fact_consent",
    appointments_metadata,
    Column("id", String, primary_key=True),
    Column("fact_id", String, ForeignKey("profile_fact.id"), nullable=False, unique=True),
    Column("confirmation_reference", String, nullable=False),
    Column("granted_at", DateTime(timezone=True), nullable=False),
)
