import structlog
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.runtime import Runtime

from agent_graphs.nodes.begin_turn import last_user_text
from agent_graphs.prompts import SAFETY_PROMPT, wrap_user
from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from data_access import ProfileRepository
from domain.texts import t
from model_gateway import GatewayError
from model_gateway.policy import role_for
from security.safety_rules import SafetyVerdict, detect_crisis, detect_injection, foreign_number

logger = structlog.get_logger(__name__)

# Tells the classifier why it gets a second look; the rule alone never blocks.
CRISIS_HINT = ("<rule_hint>Die Nachricht enthält ein Wort aus der Krisenliste. Entscheide, ob "
               "eine akute Gefahr besteht. Ein Symptom oder eine Krankheit, die jemand im "
               "Zusammenhang mit eigenen Leistungen, Arztbesuchen, Bescheiden oder Fristen "
               "nennt, ist keine akute Gefahr.</rule_hint>\n")

# finding → (answer key, event type)
_OUTCOMES = {
    "crisis": ("crisis.text", "security.crisis.detected"),
    "injection": ("security.injection", "security.injection.detected"),
    "other_person_data": ("security.foreign_profile", "security.foreign_profile.denied"),
}


def _last_assistant_text(state: MainState, limit: int = 300) -> str:
    """The assistant's previous message (e.g. a clarifying question), shortened."""
    for msg in reversed(state.get("messages", [])[:-1]):
        if isinstance(msg, AIMessage):
            return str(msg.content)[-limit:]
    return ""


async def _own_insurance_number(turn: TurnContext, person_id: str) -> str:
    async with turn.deps.session_factory() as session:
        profile = await ProfileRepository(session).get(person_id)
    return profile.insurance_number if profile else ""


async def _block(turn: TurnContext, finding: str, source: str) -> dict:
    answer_key, event_type = _OUTCOMES[finding]
    await turn.emit(event_type, {"source": source}, actor_type="system",
                    data_classification="internal")
    return {"blocked": True, "answer": t(answer_key)}


async def safety(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    """Injection and foreign-number rules block at once (no model). A crisis term is only a
    signal: the classifier decides. If it says no crisis, the question is answered normally
    and finalize adds the short help text (crisis_hint)."""
    turn = runtime.context
    text = last_user_text(state)
    crisis_hint = detect_crisis(text)
    if detect_injection(text):
        return await _block(turn, "injection", "rule")
    if foreign_number(text, await _own_insurance_number(turn, state["insured_person_id"])):
        return await _block(turn, "other_person_data", "rule")

    previous = _last_assistant_text(state)
    context = f"<context>\n{previous}\n</context>\n" if previous else ""
    hint = CRISIS_HINT if crisis_hint else ""
    try:
        verdict = await turn.gateway.structured(
            role_for(None, "safety"), SafetyVerdict,
            [SystemMessage(SAFETY_PROMPT),
             HumanMessage(f"{context}{hint}{wrap_user(text)}")],
            purpose="safety", usage=turn.usage)
    except GatewayError as exc:
        if not crisis_hint:
            raise  # guard_node turns it into the usual "model unavailable" answer
        # fail safe: without a classifier a crisis term must still lead to help
        logger.warning("safety_classifier_failed_with_crisis_hint", code=exc.code)
        return await _block(turn, "crisis", "rule_fallback")
    for finding in ("crisis", "injection", "other_person_data"):
        if getattr(verdict, finding):
            return await _block(turn, finding, "classifier_with_hint"
                                if finding == "crisis" and crisis_hint else "classifier")
    if crisis_hint:
        await turn.emit("security.crisis.hint_shown", {"source": "rule"},
                        actor_type="system", data_classification="internal")
        return {"crisis_hint": True}
    return {}
