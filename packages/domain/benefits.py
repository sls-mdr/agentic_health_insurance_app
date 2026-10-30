"""Benefit overview: grouping and the display table (Story 1)."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from domain.models import BenefitItem


class BenefitGroup(BaseModel):
    category: str
    count: int
    total_eur: Decimal
    items: list[BenefitItem]


class BenefitOverview(BaseModel):
    period_start: date | None
    period_end: date | None
    count: int
    total_eur: Decimal
    groups: list[BenefitGroup]
    table: list[dict]
    items: list[BenefitItem] = []  # flat list, date ascending


def eur(amount: Decimal) -> str:
    """German format: 1.234,50"""
    return f"{amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _diagnoses(item: BenefitItem) -> str:
    return ", ".join(f"{label} ({code})"
                     for label, code in zip(item.diagnosis_labels, item.icd10_codes))


def group_benefits(items: list[BenefitItem], start: date | None,
                   end: date | None) -> BenefitOverview:
    by_category: dict[str, list[BenefitItem]] = {}
    for item in items:
        by_category.setdefault(item.category, []).append(item)
    groups = [BenefitGroup(category=c, count=len(v), total_eur=sum((i.amount_eur for i in v),
                                                                     Decimal("0")), items=v)
              for c, v in by_category.items()]
    groups.sort(key=lambda g: (-g.total_eur, g.category))
    table = [{"Datum": i.date.strftime("%d.%m.%Y"), "Bereich": i.category,
              "Leistung": i.description, "Leistungserbringer": i.provider_name,
              "Betrag": eur(i.amount_eur), "Diagnosen": _diagnoses(i)} for i in items]
    return BenefitOverview(period_start=start, period_end=end, count=len(items),
                           total_eur=sum((i.amount_eur for i in items), Decimal("0")),
                           groups=groups, table=table, items=items)
