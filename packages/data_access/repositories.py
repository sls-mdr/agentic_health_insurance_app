from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from data_access import models as m
from domain.models import BenefitItem, DocumentSummary, InsuredProfile, ProfileSummary


class ProfileRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def related_profiles(self, person_id: str) -> list[InsuredProfile]:
        """Profiles linked via family_relation (e.g. the mother of a caring relative)."""
        profiles = [await self.get(pid) for pid in await _related_ids(self._s, person_id)]
        return [p for p in profiles if p is not None]

    async def list_profiles(self) -> list[ProfileSummary]:
        rows = (await self._s.scalars(select(m.InsuredPerson).order_by(m.InsuredPerson.id))).all()
        return [
            ProfileSummary(id=p.id, display_name=f"{p.first_name} {p.last_name}",
                           scenario=p.scenario)
            for p in rows
        ]

    async def get(self, person_id: str) -> InsuredProfile | None:
        person = await self._s.get(m.InsuredPerson, person_id)
        if person is None:
            return None
        home = await self._s.scalar(
            select(m.Address)
            .where(m.Address.person_id == person_id, m.Address.kind == "home",
                   m.Address.valid_to.is_(None))
            .order_by(m.Address.valid_from.desc())
            .limit(1)
        )
        previous = await self._s.scalars(
            select(m.Address.street)
            .where(m.Address.person_id == person_id, m.Address.kind == "home",
                   m.Address.valid_to.is_not(None)))
        return InsuredProfile(
            id=person.id, first_name=person.first_name, last_name=person.last_name,
            birth_date=person.birth_date, insurance_number=person.insurance_number,
            phone=person.phone or "", has_car=person.has_car, care_level=person.care_level,
            home_postal_code=home.postal_code if home else "",
            home_city=home.city if home else "",
            region=home.region if home else "",
            home_street=home.street if home else "",
            previous_streets=sorted(set(previous)),
        )


async def _related_ids(session: AsyncSession, person_id: str) -> list[str]:
    rows = (await session.scalars(select(m.FamilyRelation.related_person_id).where(
        m.FamilyRelation.person_id == person_id))).all()
    return sorted(set(rows))


class BenefitRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def get_history(
        self, person_id: str, start: date | None, end: date | None
    ) -> list[BenefitItem]:
        """Benefits of one person, date ascending, inclusive bounds."""
        stmt = select(m.BenefitRecord).where(m.BenefitRecord.person_id == person_id)
        if start is not None:
            stmt = stmt.where(m.BenefitRecord.date >= start)
        if end is not None:
            stmt = stmt.where(m.BenefitRecord.date <= end)
        records = (await self._s.scalars(
            stmt.order_by(m.BenefitRecord.date, m.BenefitRecord.id)
        )).all()
        treatment_ids = [r.treatment_id for r in records if r.treatment_id]
        diagnoses: dict[str, list[m.Diagnosis]] = {}
        if treatment_ids:
            for d in (await self._s.scalars(
                select(m.Diagnosis).where(m.Diagnosis.treatment_id.in_(treatment_ids))
                .order_by(m.Diagnosis.id)
            )).all():
                diagnoses.setdefault(d.treatment_id, []).append(d)
        items = []
        for r in records:
            diags = diagnoses.get(r.treatment_id or "", [])
            items.append(BenefitItem(
                date=r.date, category=r.category, description=r.description,
                provider_name=r.provider_name, amount_eur=r.amount_eur,
                icd10_codes=[d.icd10_code for d in diags],
                diagnosis_labels=[d.label for d in diags],
            ))
        return items


@dataclass(frozen=True)
class ConversationRow:
    session_id: str
    conversation_id: str
    insured_person_id: str


class ConversationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def create(self, session_id: str, conversation_id: str, person_id: str) -> None:
        self._s.add(m.Conversation(id=conversation_id, session_id=session_id,
                                   person_id=person_id))
        await self._s.flush()

    async def get_by_session(self, session_id: str) -> ConversationRow | None:
        row = await self._s.scalar(
            select(m.Conversation).where(m.Conversation.session_id == session_id)
        )
        if row is None:
            return None
        return ConversationRow(row.session_id, row.id, row.person_id)


class ContactPointRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def for_region(self, region: str, kind: str | None = None) -> list[m.ContactPoint]:
        stmt = select(m.ContactPoint).where(m.ContactPoint.region == region)
        if kind:
            stmt = stmt.where(m.ContactPoint.kind == kind)
        return list((await self._s.scalars(stmt.order_by(m.ContactPoint.id))).all())

    async def get(self, contact_point_id: str) -> m.ContactPoint | None:
        return await self._s.get(m.ContactPoint, contact_point_id)


class CallbackRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def find_by_key(self, key: str) -> m.CallbackRequest | None:
        return await self._s.scalar(
            select(m.CallbackRequest).where(m.CallbackRequest.idempotency_key == key))

    async def add(self, row: m.CallbackRequest) -> None:
        self._s.add(row)
        await self._s.flush()


class DocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def list_for(self, person_id: str, kind: str | None = None) -> list[DocumentSummary]:
        stmt = select(m.Document).where(m.Document.person_id == person_id)
        if kind:
            stmt = stmt.where(m.Document.kind == kind)
        rows = (await self._s.scalars(stmt.order_by(m.Document.created_at, m.Document.id))).all()
        return [DocumentSummary(id=r.id, kind=r.kind, title=r.title, created_at=r.created_at,
                                source=r.source) for r in rows]

    async def get(self, person_id: str, document_id: str) -> m.Document | None:
        """Only the person's own documents are visible."""
        return await self._s.scalar(select(m.Document).where(
            m.Document.id == document_id, m.Document.person_id == person_id))

    async def add(self, row: m.Document) -> str:
        self._s.add(row)
        await self._s.flush()
        return row.id

    async def find_by_key(self, key: str) -> m.Document | None:
        return await self._s.scalar(select(m.Document).where(m.Document.idempotency_key == key))


class CaseRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def add(self, row: m.Case) -> str:
        self._s.add(row)
        await self._s.flush()
        return row.id

    async def for_document(self, document_id: str) -> m.Case | None:
        return await self._s.scalar(select(m.Case).where(m.Case.document_id == document_id))
