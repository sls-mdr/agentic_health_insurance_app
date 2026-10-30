"""Model policy. M0 stub: everything runs on PRIVATE_DATA (full policy in M1)."""

from domain import UseCase
from model_gateway.roles import ModelRole


def role_for(use_case: UseCase | None, purpose: str) -> ModelRole:
    return ModelRole.PRIVATE_DATA
