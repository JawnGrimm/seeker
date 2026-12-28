"""Contribution capacity and initial adaptive-strategy primitives.

This module deliberately does not assign category percentages. It converts a
user-defined contribution schedule into comparable planning figures and records
the context needed for a later, explainable strategy conversation.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import re
from typing import Literal

from .models import MoneyLike, require_positive, to_decimal

RecurrenceUnit = Literal["day", "week", "month", "year", "once"]

_PERIODS_PER_YEAR = {
    "day": Decimal("365.2425"),
    "week": Decimal("52"),
    "month": Decimal("12"),
    "year": Decimal("1"),
}


@dataclass(frozen=True)
class ContributionSchedule:
    """A contribution amount made once or at a defined recurring interval."""

    amount: Decimal
    currency: str = "USD"
    every: int = 1
    unit: RecurrenceUnit = "month"

    def __post_init__(self) -> None:
        amount = to_decimal(self.amount, "contribution amount")
        require_positive(amount, "contribution amount")
        object.__setattr__(self, "amount", amount)

        if not re.fullmatch(r"[A-Z]{3}", self.currency):
            raise ValueError("currency must be a three-letter uppercase currency code.")
        if isinstance(self.every, bool) or not isinstance(self.every, int) or self.every <= 0:
            raise ValueError("every must be a positive integer.")
        if self.unit not in {"day", "week", "month", "year", "once"}:
            raise ValueError("unit must be day, week, month, year, or once.")
        if self.unit == "once" and self.every != 1:
            raise ValueError("a one-time contribution must use every=1.")

    @property
    def annualized_amount(self) -> Decimal | None:
        """Average annual contribution capacity; None for a one-time amount."""
        if self.unit == "once":
            return None
        return self.amount * _PERIODS_PER_YEAR[self.unit] / Decimal(self.every)

    @property
    def monthly_equivalent(self) -> Decimal | None:
        """Average monthly contribution capacity; None for a one-time amount."""
        annualized = self.annualized_amount
        return annualized / Decimal("12") if annualized is not None else None

    @property
    def description(self) -> str:
        if self.unit == "once":
            return f"{self.amount} {self.currency} once"
        return f"{self.amount} {self.currency} every {self.every} {self.unit}{'' if self.every == 1 else 's'}"


@dataclass(frozen=True)
class StrategyProfile:
    """User-supplied context; free-text goals are intentionally preserved."""

    contribution: ContributionSchedule
    goals: tuple[str, ...] = ()
    preferred_categories: tuple[str, ...] = ()
    excluded_categories: tuple[str, ...] = ()
    constraints: tuple[str, ...] = ()
    existing_collection_context: str = ""
    immediate_objective: str = ""

    def __post_init__(self) -> None:
        for field_name in ("goals", "preferred_categories", "excluded_categories", "constraints"):
            values = tuple(getattr(self, field_name))
            if any(not isinstance(value, str) or not value.strip() for value in values):
                raise ValueError(f"{field_name} must contain nonblank strings.")
            object.__setattr__(self, field_name, values)
        for field_name in ("existing_collection_context", "immediate_objective"):
            if not isinstance(getattr(self, field_name), str):
                raise TypeError(f"{field_name} must be a string.")


@dataclass(frozen=True)
class StrategyPlan:
    """An explainable initial plan, not a purchase instruction or fixed allocation."""

    currency: str
    contribution_description: str
    annualized_contribution: Decimal | None
    monthly_equivalent: Decimal | None
    allocation_policy: str
    category_allocations: None
    strategy_status: Literal["NEEDS_CONVERSATION", "READY_FOR_DISCOVERY"]
    next_actions: tuple[str, ...]
    operating_notes: tuple[str, ...]


def build_initial_strategy(profile: StrategyProfile) -> StrategyPlan:
    """Build a conservative starting plan without inventing an allocation."""
    next_actions: list[str] = []
    if not profile.goals:
        next_actions.append("Ask what the user wants the hoard to accomplish over the long term.")
    if not profile.preferred_categories and not profile.excluded_categories:
        next_actions.append("Ask which kinds of tangible acquisitions interest the user and which are out of bounds.")
    if not profile.constraints:
        next_actions.append("Clarify practical constraints such as physical possession, purchase limits, and acceptable sources.")
    if profile.immediate_objective:
        next_actions.append("Evaluate the immediate objective alongside, not automatically instead of, the long-term strategy.")
    else:
        next_actions.append("Ask whether there is a near-term acquisition or gift objective.")

    ready = bool(profile.goals and (profile.preferred_categories or profile.excluded_categories) and profile.constraints)
    if ready:
        next_actions.append("Translate the confirmed goals and constraints into category priorities, then begin discovery.")
    else:
        next_actions.append("Continue the conversation before assigning category priorities or searching on assumed preferences.")

    return StrategyPlan(
        currency=profile.contribution.currency,
        contribution_description=profile.contribution.description,
        annualized_contribution=profile.contribution.annualized_amount,
        monthly_equivalent=profile.contribution.monthly_equivalent,
        allocation_policy="ADAPTIVE_FROM_USER_GOALS",
        category_allocations=None,
        strategy_status="READY_FOR_DISCOVERY" if ready else "NEEDS_CONVERSATION",
        next_actions=tuple(next_actions),
        operating_notes=(
            "Contribution capacity is not a spending quota; unspent funds may be held for a better opportunity.",
            "No category percentages are assigned by default.",
            "An immediate gift or personal acquisition objective may be evaluated on its own merits.",
            "A recommendation to wait or make no purchase is a valid outcome.",
            "Currency amounts are not compared across currencies without an explicit exchange-rate source.",
        ),
    )
