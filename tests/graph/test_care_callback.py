import pytest

from domain.texts import t

pytestmark = pytest.mark.graph


async def test_no_callback_without_confirmation(care_env_offered):
    out = await care_env_offered.run("Ja, bitte rufen Sie mich an.")
    assert out["pending"]["tool_name"] == "request_callback"
    assert await care_env_offered.rows() == 0
    assert "Rückruf" in out["pending"]["summary"]
    data = out["pending"]["data"]
    assert data["contact_point"] and "*" in data["phone"] and data["topic"] == "Pflegeberatung"


async def test_callback_after_approve(care_env_offered):
    out = await care_env_offered.run("Ja, bitte rufen Sie mich an.")
    out = await care_env_offered.resume(out["pending"]["confirmation_id"], "approve")
    assert await care_env_offered.rows() == 1
    assert "callback.requested" in care_env_offered.event_types()
    assert out["answer"].startswith(t("care.callback_done", name="")[:20])


async def test_reject_creates_nothing(care_env_offered):
    out = await care_env_offered.run("Ja, bitte rufen Sie mich an.")
    out = await care_env_offered.resume(out["pending"]["confirmation_id"], "reject")
    assert await care_env_offered.rows() == 0 and out["answer"] == t("confirm.rejected")


async def test_failed_audit_never_claims_success(care_env_offered_kafka_down):
    env = care_env_offered_kafka_down
    out = await env.run("Ja, bitte.")
    env.publisher.fail = True
    out = await env.resume(out["pending"]["confirmation_id"], "approve")
    assert out["answer"] == t("errors.write_failed") and await env.rows() == 0
