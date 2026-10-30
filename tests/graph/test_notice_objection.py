import pytest

from agent_graphs.subgraphs.notice_objection import ReasonCollection
from domain.texts import t

pytestmark = pytest.mark.graph


async def test_no_document_without_confirmation(notice_env_explained):
    env = notice_env_explained
    env.script_reasons(ReasonCollection(reasons=["Ärztlich verordnet"], ready=True,
                                        question=None))
    out = await env.run("Ja, ich möchte Widerspruch einlegen. Der Rollator ist ärztlich "
                        "verordnet.")
    assert out["pending"]["tool_name"] == "create_objection_draft"
    assert await env.saved_documents() == 0
    assert "Widerspruch gegen Ihren Bescheid vom 12.10.2026" in out["pending"]["data"]["preview"]
    out = await env.resume(out["pending"]["confirmation_id"], "approve")
    assert await env.saved_documents() == 1 and out["notice"]["stage"] == "saved"
    assert {"objection.draft.created", "action.confirmation.granted",
            "document.saved"} <= set(env.event_types())


async def test_missing_reason_asks_question(notice_env_explained):
    env = notice_env_explained
    env.script_reasons(ReasonCollection(reasons=[], ready=False,
                                        question="Warum halten Sie die Entscheidung für falsch?"))
    out = await env.run("Ich will Widerspruch einlegen.")
    assert out["answer"] == "Warum halten Sie die Entscheidung für falsch?"
    assert out["notice"]["stage"] == "collecting_reasons" and out["pending"] is None


async def test_no_reasons_after_three_rounds_ends(notice_env_explained):
    env = notice_env_explained
    for _ in range(3):
        env.script_reasons(ReasonCollection(reasons=[], ready=False, question="Warum?"))
        out = await env.run("weiß nicht")
    assert out["answer"] == t("notice.no_reasons") and out["pending"] is None


async def test_failed_audit_never_claims_saved(notice_env_explained):
    env = notice_env_explained
    env.script_reasons(ReasonCollection(reasons=["Grund"], ready=True, question=None))
    out = await env.run("Widerspruch, weil Grund.")
    env.publisher.fail = True
    out = await env.resume(out["pending"]["confirmation_id"], "approve")
    assert out["answer"] == t("errors.write_failed") and await env.saved_documents() == 0
    assert out["notice"]["stage"] != "saved"
