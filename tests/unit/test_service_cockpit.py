from datetime import UTC, datetime
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from data_access import CallbackDetails, CockpitStats, MasterDataDetails, PersonContact
from domain.master_data import MasterDataField
from service_cockpit.data import InboxItem, LogItem
from tests.unit.test_streamlit_app import block_keys

pytestmark = pytest.mark.unit

COCKPIT = str(Path(__file__).resolve().parents[2] / "apps/service_cockpit/app.py")
NOW = datetime(2026, 11, 17, 14, 5, tzinfo=UTC)


def item(event_id: str, kind: str, event_type: str, title: str, ref_id=None,
         person="P005") -> InboxItem:
    return InboxItem(event_id=event_id, kind=kind, occurred_at=NOW, title=title,
                     event_type=event_type, conversation_id=f"conv-{event_id}",
                     insured_person_id=person, ref_id=ref_id, status="open", done_at=None)


class FakeData:
    def __init__(self, inbox=(), details=None, contacts=None, log=(), changes=None,
                 trails=None, outbox_pending=0):
        self.changes = changes or {}
        self.trails = trails or {}
        self.outbox_pending = outbox_pending
        self.items = list(inbox)
        self.details = details or {}
        self.contacts = contacts or {}
        self.log = list(log)
        self.done: list[str] = []

    def stats(self):
        return CockpitStats(open_callbacks=sum(i.kind == "callback" for i in self.items),
                            security=sum(i.kind == "security" for i in self.items),
                            objections=sum(i.kind == "objection" for i in self.items),
                            master_data=sum(i.kind == "master_data" for i in self.items),
                            outbox_pending=self.outbox_pending,
                            log_entries=len(self.log), last_occurred_at=NOW if self.log else None)

    def inbox(self, kind, status="open"):
        return [i for i in self.items if i.kind == kind and i.status == status]

    def recent_log(self, limit=30):
        return self.log[:limit]

    def callback_details(self, ref_id):
        return self.details.get(ref_id)

    def person_contact(self, person_id):
        return self.contacts.get(person_id)

    def master_data_details(self, change_id):
        return self.changes.get(change_id)

    def trail(self, event_id):
        return self.trails.get(event_id, [])

    def mark_done(self, event_id):
        self.done.append(event_id)


CALLBACK = item("e1", "callback", "callback.requested",
                "Rückruf angefragt · Anlaufstelle CP-sachsen-psp", ref_id="CB-1")
DETAILS = CallbackDetails(name="Erika Muster", phone="0151 2222222", topic="Pflegeberatung",
                          preferred_time="nachmittags", contact_point="Pflegestützpunkt Sachsen",
                          created_at=NOW)


def run_with(monkeypatch, data: FakeData) -> AppTest:
    monkeypatch.setattr("service_cockpit.app.get_data", lambda: data)
    return AppTest.from_file(COCKPIT).run()


def text_of(at: AppTest) -> str:
    return "\n".join(m.value for m in at.markdown)


def test_open_callback_card_shows_details(monkeypatch):
    at = run_with(monkeypatch, FakeData([CALLBACK], details={"CB-1": DETAILS}))
    assert not at.exception
    assert "Erika Muster" in text_of(at) and "0151 2222222" in text_of(at)
    assert any(b.label == "Erledigt" for b in at.button)


def test_callback_without_row_shows_loading(monkeypatch):
    at = run_with(monkeypatch, FakeData([CALLBACK]))
    assert not at.exception and "Details werden geladen" in text_of(at)


def test_mark_done_calls_data(monkeypatch):
    data = FakeData([CALLBACK], details={"CB-1": DETAILS})
    at = run_with(monkeypatch, data)
    next(b for b in at.button if b.label == "Erledigt").click().run()
    assert not at.exception and data.done == ["e1"]


def test_crisis_shows_person_injection_stays_anonymous(monkeypatch):
    crisis = item("s1", "security", "security.crisis.detected", "Krisenhinweis erkannt (rule)")
    inj = item("s2", "security", "security.injection.detected",
               "Manipulationsversuch erkannt (rule)", person="P003")
    contacts = {"P005": PersonContact(name="Erika Muster", phone="0151 2222222"),
                "P003": PersonContact(name="Jonas Testmann", phone="0151 5614226")}
    at = run_with(monkeypatch, FakeData([crisis, inj], contacts=contacts))
    text = text_of(at)
    assert not at.exception and "Erika Muster" in text
    assert "Jonas Testmann" not in text and "conv-s2" in text


def test_empty_database_shows_empty_states(monkeypatch):
    at = run_with(monkeypatch, FakeData())
    assert not at.exception and "Keine offenen Rückrufe" in text_of(at)


def test_tech_box_present(monkeypatch):
    log = [LogItem(event_id="l1", occurred_at=NOW, event_type="callback.requested",
                   topic="domain-events", summary="Rückruf angefragt", conversation_id="k",
                   use_case=None, actor_type="tool")]
    at = run_with(monkeypatch, FakeData(log=log))
    assert "tech-cockpit" in block_keys(at.main)
    assert "service-cockpit" in text_of(at) and "Rückruf angefragt" in text_of(at)


def test_callback_time_is_german_in_card(monkeypatch):
    details = DETAILS.model_copy(update={"preferred_time": "morning"})
    at = run_with(monkeypatch, FakeData([CALLBACK], details={"CB-1": details}))
    assert "vormittags" in text_of(at) and "morning" not in text_of(at)


def test_user_text_cannot_inject_markdown(monkeypatch):
    details = DETAILS.model_copy(update={"topic": "![x](http://evil.example/p.png) **laut**"})
    at = run_with(monkeypatch, FakeData([CALLBACK], details={"CB-1": details}))
    text = text_of(at)
    assert "![x](http" not in text and "**laut**" not in text


CHANGE = item("e9", "master_data", "master_data.changed",
              "Stammdaten geändert: Adresse · Vorgang MD-1", ref_id="MD-1", person="P001")
DETAILS_MD = MasterDataDetails(
    name="Max Beispiel", field=MasterDataField.ADDRESS, changed_at=NOW,
    before={"street": "Lindenstraße 4", "postal_code": "10115", "city": "Berlin"},
    after={"street": "Rosenweg 8", "postal_code": "04109", "city": "Leipzig"})
TRAIL = [LogItem(event_id=f"t{i}", occurred_at=NOW, event_type=event_type, topic=topic,
                 summary=f"Schritt {i}", conversation_id="conv-e9", use_case=None,
                 actor_type="tool", correlation_id="corr")
         for i, (event_type, topic) in enumerate([
             ("customer.message.received", "customer-interactions"),
             ("action.confirmation.granted", "customer-interactions"),
             ("master_data.changed", "domain-events")])]


def test_change_card_shows_before_after_and_trail(monkeypatch):
    at = run_with(monkeypatch, FakeData([CHANGE], changes={"MD-1": DETAILS_MD},
                                        trails={"e9": TRAIL}))
    assert not at.exception
    table = at.table[0].value.to_string()
    assert "Lindenstraße 4" in table and "Rosenweg 8" in table
    text = text_of(at)
    assert "Max Beispiel" in text and "change-e9" in block_keys(at.main)
    steps = [text.index(f"`{e.event_type}`") for e in TRAIL]
    assert steps == sorted(steps)


def test_change_can_be_marked_done(monkeypatch):
    data = FakeData([CHANGE], changes={"MD-1": DETAILS_MD})
    at = run_with(monkeypatch, data)
    next(b for b in at.button if b.label == "Erledigt").click().run()
    assert not at.exception and data.done == ["e9"]


def test_change_without_history_shows_loading(monkeypatch):
    at = run_with(monkeypatch, FakeData([CHANGE]))
    assert not at.exception and "Details werden geladen" in text_of(at)


def test_address_cannot_inject_markdown(monkeypatch):
    bad = DETAILS_MD.model_copy(update={
        "after": DETAILS_MD.after | {"city": "![x](http://evil.example/p.png)"}})
    at = run_with(monkeypatch, FakeData([CHANGE], changes={"MD-1": bad}))
    assert not at.exception and "![x](http" not in at.table[0].value.to_string()


def test_tech_box_shows_waiting_outbox_events(monkeypatch):
    at = run_with(monkeypatch, FakeData(outbox_pending=7))
    assert "Outbox: 7 Ereignisse warten" in text_of(at)
