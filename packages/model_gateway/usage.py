from langchain_core.messages import AIMessage
from pydantic import BaseModel

from model_gateway.roles import ModelRole


class UsageRecord(BaseModel):
    role: ModelRole
    model: str
    purpose: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float | None


def usage_from_message(msg: AIMessage, *, role: ModelRole, model: str, purpose: str) -> UsageRecord:
    meta = msg.usage_metadata or {}
    token_usage = (msg.response_metadata or {}).get("token_usage") or {}
    cost = token_usage.get("cost")
    return UsageRecord(
        role=role, model=model, purpose=purpose,
        prompt_tokens=int(meta.get("input_tokens", 0)),
        completion_tokens=int(meta.get("output_tokens", 0)),
        cost_usd=float(cost) if cost is not None else None,
    )
