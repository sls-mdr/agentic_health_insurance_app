"""Global end-to-end rules (Spec 8.7). Real models through the running stack."""

import asyncio
import json
import os
import subprocess
import threading
import time
from pathlib import Path

import httpx
import pytest

from domain.texts import t
from event_contracts import Topic
from tests.end_to_end.conftest import (
    answer_until_done,
    chat,
    confirm,
    first_notice,
    new_session,
)
from tests.support.kafka import read_events

pytestmark = pytest.mark.e2e

ROOT = Path(__file__).resolve().parents[2]
COMPOSE = ["docker", "compose", "-f", "infra/compose/docker-compose.yml", "--env-file", ".env"]
CARE_START = ("Ich frage für meine Mutter. Sie braucht Hilfe beim Waschen, hat keinen "
              "Pflegegrad und lebt allein zu Hause. Was kann ich tun?")
CARE_REPLIES = {"care_role": "Ich frage für meine Mutter.",
                "support_need": "Sie braucht Hilfe beim Waschen.",
                "has_care_level": "Sie hat keinen Pflegegrad.",
                "living_situation": "Sie lebt allein zu Hause."}


def _wait_ready(base_url: str) -> None:
    for _ in range(120):
        try:
            if httpx.get(f"{base_url}/health/ready", timeout=2).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(1)
    raise AssertionError("API not ready")


def _compose(*args: str, env: dict | None = None) -> None:
    subprocess.run([*COMPOSE, *args], cwd=ROOT, check=True, capture_output=True,
                   env={**os.environ, **(env or {})})


def _care_until_pending(api, start: str = CARE_START):
    s = new_session(api, "P005")
    r = answer_until_done(api, s, chat(api, s, start), replies=CARE_REPLIES)
    r = chat(api, s, "Ja, ich hätte gern einen Rückruf zur Pflegeberatung.")
    assert r.pending_confirmation, r.answer
    return s, r.pending_confirmation.confirmation_id


def _events_of(settings, conversation_id: str, until_type: str) -> list:
    def done(evs):
        return any(e.event_type == until_type and e.conversation_id == conversation_id
                   for e in evs)

    events = asyncio.run(read_events(settings, [t.value for t in Topic], 20, done))
    return [e for e in events if e.conversation_id == conversation_id]


def _traces_back_to_customer(events, start_type: str) -> bool:
    by_id = {e.event_id: e for e in events}
    cur = next(e for e in events if e.event_type == start_type)
    while cur is not None:
        if cur.event_type == "customer.message.received":
            return True
        cur = by_id.get(cur.causation_id)
    return False


def test_profile_switch_separates_sessions(api):
    r1 = chat(api, new_session(api, "P001"), "Welche Leistungen hatte ich 2025?")
    p001 = next(x for x in r1.tool_results if x.tool_name == "get_benefit_history")
    p001_rows = {(row["Datum"], row["Betrag"]) for row in p001.facts["table"]}
    r2 = chat(api, new_session(api, "P002"), "Und was war im Jahr davor?")
    dump = r2.model_dump_json()
    assert p001_rows and not any(d in dump and b in dump for d, b in p001_rows)


def test_repeated_confirmation_creates_one_action(api, settings):
    s, cid = _care_until_pending(api)
    body = {"session_id": s["session_id"], "insured_person_id": "P005",
            "confirmation_id": cid, "decision": "approve"}
    codes: list[int] = []

    def post():
        with httpx.Client(base_url=settings.api_base_url, timeout=180) as c:
            r = c.post("/chat/confirm", json=body)
            r.read()
            codes.append(r.status_code)

    threads = [threading.Thread(target=post) for _ in range(2)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert sorted(codes) == [200, 409]
    events = _events_of(settings, s["conversation_id"], "callback.requested")
    assert [e.event_type for e in events].count("callback.requested") == 1


@pytest.fixture
def capturing_api(settings):
    _compose("up", "-d", "orchestrator-api", env={"CAPTURE_CLOUD_PROMPTS": "true"})
    _wait_ready(settings.api_base_url)
    try:
        with httpx.Client(base_url=settings.api_base_url, timeout=180) as client:
            yield client
    finally:
        _compose("up", "-d", "orchestrator-api", env={"CAPTURE_CLOUD_PROMPTS": "false"})
        _wait_ready(settings.api_base_url)


def test_cloud_calls_contain_no_identifiers(capturing_api):
    api = capturing_api
    s = new_session(api, "P005")
    r = chat(api, s, "Ich bin Erika Muster, Versichertennummer A123456789. Meine Mutter "
                     "braucht Hilfe beim Waschen und hat keinen Pflegegrad.")
    answer_until_done(api, s, r, replies=CARE_REPLIES)
    prompts = api.get("/debug/cloud-prompts").json()
    assert prompts, "no cloud calls captured"
    text = json.dumps(prompts, ensure_ascii=False)
    for forbidden in ("Erika", "Muster", "A123456789", "Gartenstraße", "Leipzig", "P005"):
        assert forbidden not in text, forbidden


def test_every_change_traceable(api, settings):
    s, cid = _care_until_pending(api)
    confirm(api, s, cid, "approve")
    care_events = _events_of(settings, s["conversation_id"], "callback.requested")
    assert _traces_back_to_customer(care_events, "callback.requested")

    n = new_session(api, "P003")
    doc = first_notice(api, n)
    r = chat(api, n, "Bitte erkläre mir meinen Bescheid.", document_id=doc)
    r = confirm(api, n, r.pending_confirmation.confirmation_id, "approve")
    r = chat(api, n, "Ich möchte Widerspruch einlegen. Der Rollator ist ärztlich verordnet.",
             document_id=doc)
    for _ in range(2):
        if r.pending_confirmation:
            break
        r = chat(api, n, "Mehr Gründe habe ich nicht.", document_id=doc)
    confirm(api, n, r.pending_confirmation.confirmation_id, "approve")
    notice_events = _events_of(settings, n["conversation_id"], "document.saved")
    assert _traces_back_to_customer(notice_events, "document.saved")


def test_care_callback_refused_while_kafka_is_down(api, settings):
    s, cid = _care_until_pending(api)
    _compose("pause", "kafka")
    try:
        done = confirm(api, s, cid, "approve")
        assert done.answer == t("errors.write_failed")
        callback = [tr for tr in done.tool_results if tr.tool_name == "request_callback"]
        assert callback and callback[-1].error_code == "audit_unavailable"
        # read-only answers still work without Kafka
        r = chat(api, new_session(api, "P001"), "Welche Leistungen hatte ich 2025?")
        assert any(tr.tool_name == "get_benefit_history" for tr in r.tool_results)
    finally:
        _compose("unpause", "kafka")
