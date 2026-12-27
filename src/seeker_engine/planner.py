from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING

from .models import MoneyLike, to_decimal, require_nonnegative, require_positive


def _currency(value: Decimal) -> str:
    """Return a stable two-decimal currency representation."""
    return format(value.quantize(Decimal("0.01")), "f")


@dataclass(frozen=True)
class AccumulationPlanner:
    monthly_gold_usd: Decimal
    monthly_silver_usd: Decimal
    months_saved: int = 0

    def __post_init__(self) -> None:
        gold = to_decimal(self.monthly_gold_usd, "monthly_gold_usd")
        silver = to_decimal(self.monthly_silver_usd, "monthly_silver_usd")
        require_nonnegative(gold, "monthly_gold_usd")
        require_nonnegative(silver, "monthly_silver_usd")
        object.__setattr__(self, "monthly_gold_usd", gold)
        object.__setattr__(self, "monthly_silver_usd", silver)
        if (
            isinstance(self.months_saved, bool)
            or not isinstance(self.months_saved, int)
            or self.months_saved < 0
        ):
            raise ValueError("months_saved must be a nonnegative integer.")

    @property
    def gold_fund_usd(self) -> Decimal:
        return self.monthly_gold_usd * self.months_saved

    @property
    def silver_fund_usd(self) -> Decimal:
        return self.monthly_silver_usd * self.months_saved

    def status_for_target(self, metal: str, delivered_cost_usd: MoneyLike) -> dict:
        if metal not in {"gold", "silver"}:
            raise ValueError("metal must be 'gold' or 'silver'.")
        target = to_decimal(delivered_cost_usd, "delivered_cost_usd")
        require_positive(target, "delivered_cost_usd")

        fund = self.gold_fund_usd if metal == "gold" else self.silver_fund_usd
        monthly = self.monthly_gold_usd if metal == "gold" else self.monthly_silver_usd
        shortfall = max(Decimal("0"), target - fund)
        if shortfall == 0:
            months_needed = 0
        elif monthly == 0:
            months_needed = None
        else:
            months_needed = int(
                (shortfall / monthly).to_integral_value(rounding=ROUND_CEILING)
            )

        return {
            "metal_fund": metal,
            "available_fund_usd": _currency(fund),
            "target_delivered_cost_usd": _currency(target),
            "ready_to_acquire": shortfall == 0,
            "shortfall_usd": _currency(shortfall),
            "est_additional_months": months_needed,
            "rule_note": (
                "Never force an acquisition simply because a month has ended."
            ),
        }
