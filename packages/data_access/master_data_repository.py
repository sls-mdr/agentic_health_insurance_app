from datetime import date
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from data_access import models as m
from domain.master_data import ChangeCheck, MasterDataField, region_for


class MasterDataRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def _home(self, person_id: str) -> m.Address | None:
        return await self._s.scalar(
            select(m.Address).where(m.Address.person_id == person_id, m.Address.kind == "home",
                                    m.Address.valid_to.is_(None))
            .order_by(m.Address.valid_from.desc()).limit(1))

    async def current(self, person_id: str, *, lock: bool = False
                      ) -> dict[MasterDataField, dict[str, str]] | None:
        """Current values; lock=True holds the person row until the transaction ends."""
        stmt = select(m.InsuredPerson).where(m.InsuredPerson.id == person_id)
        person = await self._s.scalar(stmt.with_for_update() if lock else stmt)
        if person is None:
            return None
        home = await self._home(person_id)
        address = {"street": home.street, "postal_code": home.postal_code,
                   "city": home.city} if home else {}
        return {MasterDataField.ADDRESS: address,
                MasterDataField.GENDER_ENTRY: {"value": person.gender_entry},
                MasterDataField.INSURANCE_STATUS: {"value": person.insurance_status}}

    async def apply(self, person_id: str, check: ChangeCheck, today: date,
                    key: str) -> m.MasterDataHistory:
        """Write a valid change and its history entry. The caller commits."""
        if check.field == MasterDataField.ADDRESS:
            home = await self._home(person_id)
            if home is not None:
                home.valid_to = today
            self._s.add(m.Address(id=f"AD-{uuid4().hex[:10]}", person_id=person_id, kind="home",
                                  region=region_for(check.after["postal_code"]) or "",
                                  valid_from=today, **check.after))
        else:
            person = await self._s.get_one(m.InsuredPerson, person_id)
            setattr(person, check.field.value, check.after["value"])
        entry = m.MasterDataHistory(
            id=f"MD-{uuid4().hex[:10]}", person_id=person_id, field=check.field.value,
            old_value=check.before, new_value=check.after, valid_from=today,
            idempotency_key=key)
        self._s.add(entry)
        await self._s.flush()
        return entry

    async def find_by_key(self, person_id: str, key: str) -> m.MasterDataHistory | None:
        return await self._s.scalar(select(m.MasterDataHistory).where(
            m.MasterDataHistory.person_id == person_id,
            m.MasterDataHistory.idempotency_key == key))
