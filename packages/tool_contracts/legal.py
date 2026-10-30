from domain import UseCase
from domain.deadlines import DeadlineInput, DeadlineResult
from tool_contracts.base import ToolSpec
from tool_contracts.knowledge import SearchKnowledgeInput, SearchKnowledgeOutput

CALCULATE_DEADLINE_SPEC = ToolSpec(
    name="calculate_deadline",
    purpose="Berechnet die Widerspruchsfrist eines Bescheids nach festen Regeln.",
    input_model=DeadlineInput, output_model=DeadlineResult,
    use_cases=frozenset({UseCase.NOTICE_OBJECTION}), data_classification="personal",
    has_side_effect=False, timeout_s=5, error_codes=frozenset({"invalid_arguments", "timeout"}),
    idempotent=True, display="kv")

SEARCH_LEGAL_SPEC = ToolSpec(
    name="search_legal_knowledge",
    purpose="Sucht in Gesetzestexten und Merkblättern zu Bescheid und Widerspruch.",
    input_model=SearchKnowledgeInput, output_model=SearchKnowledgeOutput,
    use_cases=frozenset({UseCase.NOTICE_OBJECTION}), data_classification="public",
    has_side_effect=False, timeout_s=15,
    error_codes=frozenset({"invalid_arguments", "timeout", "store_unavailable"}),
    idempotent=True, display="kv")
