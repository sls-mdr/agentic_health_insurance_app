"""SQLAlchemy ORM models for the implemented subset of Spec 5.1."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

JsonType = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    pass


class InsuredPerson(Base):
    __tablename__ = "insured_person"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    first_name: Mapped[str] = mapped_column(Text)
    last_name: Mapped[str] = mapped_column(Text)
    birth_date: Mapped[date] = mapped_column(Date)
    insurance_number: Mapped[str] = mapped_column(String(10), unique=True)
    phone: Mapped[str | None] = mapped_column(Text, nullable=True)
    email: Mapped[str | None] = mapped_column(Text, nullable=True)
    has_car: Mapped[bool] = mapped_column(Boolean, default=False)
    care_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    scenario: Mapped[str] = mapped_column(Text)
    gender_entry: Mapped[str] = mapped_column(
        Text, default="keine Angabe", server_default="keine Angabe")
    insurance_status: Mapped[str] = mapped_column(
        Text, default="pflichtversichert", server_default="pflichtversichert")


class FamilyRelation(Base):
    __tablename__ = "family_relation"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    person_id: Mapped[str] = mapped_column(ForeignKey("insured_person.id"), index=True)
    related_person_id: Mapped[str] = mapped_column(ForeignKey("insured_person.id"))
    relation: Mapped[str] = mapped_column(Text)


class Address(Base):
    __tablename__ = "address"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    person_id: Mapped[str] = mapped_column(ForeignKey("insured_person.id"), index=True)
    kind: Mapped[str] = mapped_column(Text)
    street: Mapped[str] = mapped_column(Text)
    postal_code: Mapped[str] = mapped_column(Text)
    city: Mapped[str] = mapped_column(Text)
    region: Mapped[str] = mapped_column(Text)
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)


class MasterDataHistory(Base):
    """Before and after of every change. Kafka events only refer to it by `id` (change_id)."""

    __tablename__ = "master_data_history"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    person_id: Mapped[str] = mapped_column(ForeignKey("insured_person.id"), index=True)
    field: Mapped[str] = mapped_column(Text)
    old_value: Mapped[dict[str, Any]] = mapped_column(JsonType)
    new_value: Mapped[dict[str, Any]] = mapped_column(JsonType)
    valid_from: Mapped[date] = mapped_column(Date)  # from when the new value applies
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    idempotency_key: Mapped[str] = mapped_column(Text, unique=True)


class Treatment(Base):
    __tablename__ = "treatment"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    person_id: Mapped[str] = mapped_column(ForeignKey("insured_person.id"), index=True)
    date: Mapped[date] = mapped_column(Date)
    provider_name: Mapped[str] = mapped_column(Text)
    provider_type: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)


class Diagnosis(Base):
    __tablename__ = "diagnosis"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    treatment_id: Mapped[str] = mapped_column(ForeignKey("treatment.id"), index=True)
    icd10_code: Mapped[str] = mapped_column(Text)
    label: Mapped[str] = mapped_column(Text)


class BenefitRecord(Base):
    __tablename__ = "benefit_record"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    person_id: Mapped[str] = mapped_column(ForeignKey("insured_person.id"), index=True)
    treatment_id: Mapped[str | None] = mapped_column(ForeignKey("treatment.id"), nullable=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    category: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    amount_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    provider_name: Mapped[str] = mapped_column(Text)


class Document(Base):
    __tablename__ = "document"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    person_id: Mapped[str] = mapped_column(ForeignKey("insured_person.id"), index=True)
    kind: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    content_text: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text)
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata", JsonType, default=dict)
    idempotency_key: Mapped[str | None] = mapped_column(Text, unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Case(Base):
    __tablename__ = "case"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    person_id: Mapped[str] = mapped_column(ForeignKey("insured_person.id"), index=True)
    kind: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    document_id: Mapped[str | None] = mapped_column(ForeignKey("document.id"), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(Text, unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ContactPoint(Base):
    __tablename__ = "contact_point"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    region: Mapped[str] = mapped_column(Text, index=True)
    postal_code_prefix: Mapped[str] = mapped_column(Text)
    phone: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)


class CallbackRequest(Base):
    __tablename__ = "callback_request"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    person_id: Mapped[str] = mapped_column(ForeignKey("insured_person.id"), index=True)
    contact_point_id: Mapped[str] = mapped_column(ForeignKey("contact_point.id"))
    topic: Mapped[str] = mapped_column(Text)
    phone: Mapped[str] = mapped_column(Text)
    preferred_time: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text)
    idempotency_key: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Conversation(Base):
    __tablename__ = "conversation"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    session_id: Mapped[str] = mapped_column(Text, unique=True)
    person_id: Mapped[str] = mapped_column(ForeignKey("insured_person.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Message(Base):
    __tablename__ = "message"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversation.id"), index=True)
    role: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    response_json: Mapped[dict[str, Any] | None] = mapped_column(JsonType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class AuditOutbox(Base):
    """Events waiting for, or already published to, Kafka (Spec 6.5). `id` is the send order."""

    __tablename__ = "audit_outbox"
    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"),
                                    primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(Text, unique=True)
    event_type: Mapped[str] = mapped_column(Text)
    envelope: Mapped[dict[str, Any]] = mapped_column(JsonType)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)  # error class only


class ServiceEventLog(Base):
    """Every event the service worker has read (design 2026-11-17, service cockpit)."""

    __tablename__ = "service_event_log"
    event_id: Mapped[str] = mapped_column(Text, primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    event_type: Mapped[str] = mapped_column(Text)
    topic: Mapped[str] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    conversation_id: Mapped[str] = mapped_column(Text)
    use_case: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor_type: Mapped[str] = mapped_column(Text)
    correlation_id: Mapped[str | None] = mapped_column(Text, nullable=True, index=True)
    causation_id: Mapped[str | None] = mapped_column(Text, nullable=True)


class ServiceInbox(Base):
    """Work items for the service team: master-data changes, callbacks, security hints,
    objection drafts."""

    __tablename__ = "service_inbox"
    event_id: Mapped[str] = mapped_column(Text, primary_key=True)
    # master_data | callback | security | objection
    kind: Mapped[str] = mapped_column(Text, index=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    title: Mapped[str] = mapped_column(Text)
    event_type: Mapped[str] = mapped_column(Text)
    conversation_id: Mapped[str] = mapped_column(Text)
    insured_person_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    ref_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, default="open")  # open | done
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
