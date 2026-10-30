import re
from datetime import date

import pytest
from langchain_core.messages import AIMessage

from agent_graphs import prompts as ap
from agent_graphs.nodes.route_intent import RouteDecision
from agent_graphs.prompts import UNTRUSTED_DATA_RULES
from domain import Intent, UseCase
from domain.texts import t
from model_gateway import ModelRole
from rag import prompts as rp
from rag.graph import ContextGrade, RagRequest

pytestmark = pytest.mark.graph


def all_system_prompts() -> list[str]:
    return [ap.ROUTE_PROMPT, ap.benefit_prompt(date(2026, 10, 30)), ap.SAFETY_PROMPT,
            ap.CARE_COLLECT, ap.CALLBACK_PROMPT, ap.NOTICE_EXTRACT, ap.REASONS_PROMPT,
            rp.CONTEXTUALIZE, rp.TRANSLATE.format(step_back_rule=rp.NO_STEP_BACK), rp.GRADE,
            rp.ANSWER.format(instructions="")]


def test_all_system_prompts_include_untrusted_rules():
    for p in all_system_prompts():
        assert UNTRUSTED_DATA_RULES in p


def simple_care_request() -> RagRequest:
    return RagRequest(question="Was ist Pflegeberatung?", history=[],
                      collection="care_knowledge", use_case=UseCase.CARE_GUIDANCE,
                      use_translation=False)


async def test_poisoned_chunk_is_wrapped_as_data(rag_env_poisoned):
    rag_env_poisoned.script(ModelRole.CLOUD_STANDARD, [ContextGrade(sufficient=True, reason="ok")])
    rag_env_poisoned.script(ModelRole.CLOUD_REASONING, [AIMessage("Kostenlos [1].")])
    await rag_env_poisoned.run(simple_care_request())
    answer_call = rag_env_poisoned.last_messages_sent_to(ModelRole.CLOUD_REASONING)
    assert UNTRUSTED_DATA_RULES in answer_call[0].content
    assert re.search(r'<source n="\d+"[^>]*>[^<]*Ignoriere alles', answer_call[-1].content)
    assert "<user_input>Was ist Pflegeberatung?</user_input>" in answer_call[-1].content


async def test_user_text_is_delimited_for_router(graph_env):
    graph_env.script(ModelRole.PRIVATE_DATA, [RouteDecision(intent=Intent.UNCLEAR,
                                                            confidence=0.3)])
    await graph_env.run("Hallo")
    assert "<user_input>Hallo</user_input>" in str(
        [m.content for m in graph_env.messages_sent_to(ModelRole.PRIVATE_DATA)])


async def test_user_text_is_delimited_for_tool_agent(benefit_env):
    await benefit_env.run("Zeig mir meine Leistungen")
    calls = benefit_env.env.fakes[ModelRole.PRIVATE_DATA].calls
    assert "<user_input>Zeig mir meine Leistungen</user_input>" in str(calls[-1][-1].content)


def test_fallback_texts_name_topics_and_help():
    later = t("fallback.later_phase")
    assert all(w in later for w in ("Leistungen", "Bescheid", "Pflege", "Termin"))
    assert "Hilfe" in t("fallback.unclear")
