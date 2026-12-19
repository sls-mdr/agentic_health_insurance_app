"""PersonDirectory for the appointments package, backed by the main app's master data."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from appointments.models import PersonInfo
from data_access.models import Address, InsuredPerson

DEMO_PERSON_IDS = ("P101", "P102", "P103")


class MainPersonDirectory:
    """Reads insured_person and the current (valid_to IS NULL) address rows. Read only."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession],
                 demo_ids: tuple[str, ...] = DEMO_PERSON_IDS):
        self._sf = session_factory
        self._demo_ids = demo_ids

    async def get(self, person_id: str) -> PersonInfo | None:
        async with self._sf() as s:
            row = await s.get(InsuredPerson, person_id)
            return None if row is None else (await self._build(s, [row]))[0]

    async def list_demo(self) -> list[PersonInfo]:
        async with self._sf() as s:
            rows = (await s.scalars(select(InsuredPerson).where(
                InsuredPerson.id.in_(self._demo_ids)).order_by(InsuredPerson.id))).all()
            return await self._build(s, list(rows))

    @staticmethod
    async def _build(s: AsyncSession, rows: list[InsuredPerson]) -> list[PersonInfo]:
        ids = [r.id for r in rows]
        addrs = (await s.scalars(select(Address).where(
            Address.person_id.in_(ids), Address.valid_to.is_(None)))).all()
        refs: dict[str, dict[str, str | None]] = {i: {"home": None, "work": None} for i in ids}
        valid: dict[str, dict[str, date]] = {i: {} for i in ids}
        for a in addrs:
            if a.kind in ("home", "work"):
                refs[a.person_id][a.kind] = a.id
                valid[a.person_id][a.kind] = a.valid_from
        return [
            PersonInfo(
                id=r.id, display_name=f"{r.first_name} {r.last_name}", has_car=r.has_car,
                insurance_number=r.insurance_number,
                current_address_ref=refs[r.id], address_valid_from=valid[r.id])
            for r in rows
        ]
