"""Token and cost tracking from OpenRouter responses."""

from dataclasses import dataclass

from langchain_core.messages import AIMessage


@dataclass(frozen=True)
class TurnCost:
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0

    def __add__(self, other: "TurnCost") -> "TurnCost":
        return TurnCost(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.cost_usd + other.cost_usd,
        )


class CostTracker:
    """Adds up the cost of model calls (per message and per conversation)."""

    def __init__(self) -> None:
        self.total = TurnCost()

    def add(self, msg: AIMessage) -> TurnCost:
        usage = msg.usage_metadata or {}
        token_usage = (msg.response_metadata or {}).get("token_usage") or {}
        cost = token_usage.get("cost")
        turn = TurnCost(
            input_tokens=int(usage.get("input_tokens") or 0),
            output_tokens=int(usage.get("output_tokens") or 0),
            cost_usd=float(cost) if isinstance(cost, int | float) else 0.0,
        )
        self.total = self.total + turn
        return turn
