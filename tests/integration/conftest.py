import os

import pytest

from data_access import make_engine, make_session_factory


@pytest.fixture
async def session():
    # DATABASE_URL alone is enough; full Settings need model keys.
    url = os.environ.get("DATABASE_URL", "postgresql+psycopg://kk:kk@localhost:5432/kk")
    engine = make_engine(url)
    async with make_session_factory(engine)() as s:
        yield s
    await engine.dispose()


@pytest.fixture
def settings():
    """Settings from .env; model names are not needed by integration tests."""
    from pydantic import ValidationError

    from app_settings import Settings

    try:
        return Settings()
    except ValidationError:
        return Settings(model_private_data="unset", model_cloud_standard="unset",
                        model_cloud_reasoning="unset")



def _db_url() -> str:
    return os.environ.get("DATABASE_URL", "postgresql+psycopg://kk:kk@localhost:5432/kk")


TEST_KEYS = ("conf-1", "conf-2", "conf-3")


@pytest.fixture
async def tool_ctx_db():
    """ToolCallContext for P005 on the real database; removes rows of test keys."""
    from datetime import date

    from sqlalchemy import delete

    from data_access.models import CallbackRequest
    from event_contracts import EventContext, InMemoryEventPublisher
    from tool_contracts import ToolCallContext

    engine = make_engine(_db_url())
    factory = make_session_factory(engine)

    async def cleanup():
        async with factory() as s:
            await s.execute(delete(CallbackRequest).where(
                CallbackRequest.idempotency_key.in_(TEST_KEYS)))
            await s.commit()

    await cleanup()
    ctx = ToolCallContext(insured_person_id="P005", conversation_id="it-care",
                          events=EventContext(correlation_id="c", conversation_id="it-care",
                                              insured_person_id="P005"),
                          publisher=InMemoryEventPublisher(), session_factory=factory,
                          today=date(2026, 10, 30))
    yield ctx
    await cleanup()
    await engine.dispose()


async def cp_id_for_async(person_id: str, foreign: bool = False) -> str:
    from sqlalchemy import select

    from data_access.models import Address, ContactPoint

    engine = make_engine(_db_url())
    async with make_session_factory(engine)() as s:
        region = await s.scalar(select(Address.region).where(
            Address.person_id == person_id, Address.kind == "home",
            Address.valid_to.is_(None)))
        op = ContactPoint.region != region if foreign else ContactPoint.region == region
        cp = await s.scalar(select(ContactPoint.id).where(op).order_by(ContactPoint.id))
    await engine.dispose()
    return cp


async def count_callbacks(person_id: str, key: str | None = None) -> int:
    from sqlalchemy import func, select

    from data_access.models import CallbackRequest

    engine = make_engine(_db_url())
    async with make_session_factory(engine)() as s:
        stmt = select(func.count()).select_from(CallbackRequest).where(
            CallbackRequest.person_id == person_id)
        if key:
            stmt = stmt.where(CallbackRequest.idempotency_key == key)
        else:
            stmt = stmt.where(CallbackRequest.idempotency_key.in_(TEST_KEYS))
        n = await s.scalar(stmt)
    await engine.dispose()
    return int(n or 0)


SAVE_KEYS = ("save-1", "save-2")


@pytest.fixture
async def tool_ctx_db_p003():
    from datetime import date

    from sqlalchemy import delete, select

    from data_access.models import Case, Document
    from event_contracts import EventContext, InMemoryEventPublisher
    from tool_contracts import ToolCallContext

    engine = make_engine(_db_url())
    factory = make_session_factory(engine)

    async def cleanup():
        async with factory() as s:
            ids = (await s.scalars(select(Document.id).where(
                Document.idempotency_key.in_(SAVE_KEYS)))).all()
            await s.execute(delete(Case).where(Case.document_id.in_(ids)))
            await s.execute(delete(Document).where(Document.id.in_(ids)))
            await s.commit()

    await cleanup()
    ctx = ToolCallContext(insured_person_id="P003", conversation_id="it-notice",
                          events=EventContext(correlation_id="c", conversation_id="it-notice",
                                              insured_person_id="P003"),
                          publisher=InMemoryEventPublisher(), session_factory=factory,
                          today=date(2026, 10, 30))
    ctx.count_saved = lambda key: _count_saved(factory, key)
    yield ctx
    await cleanup()
    await engine.dispose()


async def _count_saved(factory, key: str) -> tuple[int, int]:
    from sqlalchemy import func, select

    from data_access.models import Case, Document

    async with factory() as s:
        docs = await s.scalar(select(func.count()).select_from(Document).where(
            Document.idempotency_key == key))
        cases = await s.scalar(select(func.count()).select_from(Case).where(
            Case.document_id.in_(select(Document.id).where(Document.idempotency_key == key))))
    return int(docs or 0), int(cases or 0)


@pytest.fixture
def settings_demo():
    from infra.seed.migrate_and_seed import InfraSettings

    return InfraSettings(app_profile="demo")


async def add_callback_row(person_id: str) -> None:
    from data_access.models import CallbackRequest

    engine = make_engine(_db_url())
    async with make_session_factory(engine)() as s:
        s.add(CallbackRequest(id="CB-reset-test", person_id=person_id,
                              contact_point_id="CP-sachsen-bs", topic="x", phone="0",
                              status="requested", idempotency_key="reset-test"))
        await s.commit()
    await engine.dispose()


async def count_persons() -> int:
    from sqlalchemy import func, select

    from data_access.models import InsuredPerson

    engine = make_engine(_db_url())
    async with make_session_factory(engine)() as s:
        n = await s.scalar(select(func.count()).select_from(InsuredPerson))
    await engine.dispose()
    return int(n or 0)


async def count_all_callbacks(person_id: str) -> int:
    from sqlalchemy import func, select

    from data_access.models import CallbackRequest

    engine = make_engine(_db_url())
    async with make_session_factory(engine)() as s:
        n = await s.scalar(select(func.count()).select_from(CallbackRequest).where(
            CallbackRequest.person_id == person_id))
    await engine.dispose()
    return int(n or 0)


@pytest.fixture
def api(settings):
    import httpx

    with httpx.Client(base_url=settings.api_base_url, timeout=180) as client:
        yield client


def care_flow_until_pending(api):
    """Real-model care flow for P005 up to the callback confirmation."""
    from tests.end_to_end.conftest import answer_until_done, chat, new_session

    s = new_session(api, "P005")
    r = chat(api, s, "Ich frage für meine Mutter. Sie braucht Hilfe beim Waschen, hat keinen "
                     "Pflegegrad und lebt allein zu Hause. Was kann ich tun?")
    r = answer_until_done(api, s, r, replies={
        "care_role": "Ich frage für meine Mutter.",
        "support_need": "Sie braucht Hilfe beim Waschen.",
        "has_care_level": "Sie hat keinen Pflegegrad.",
        "living_situation": "Sie lebt allein zu Hause."})
    r = chat(api, s, "Ja, ich hätte gern einen Rückruf zur Pflegeberatung.")
    assert r.pending_confirmation and r.pending_confirmation.kind == "action", r.answer
    return s, r.pending_confirmation.confirmation_id


async def count_callbacks_with_key(key: str) -> int:
    from sqlalchemy import func, select

    from data_access.models import CallbackRequest

    engine = make_engine(_db_url())
    async with make_session_factory(engine)() as s:
        n = await s.scalar(select(func.count()).select_from(CallbackRequest).where(
            CallbackRequest.idempotency_key == key))
    await engine.dispose()
    return int(n or 0)
