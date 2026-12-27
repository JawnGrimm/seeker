from __future__ import annotations

from decimal import Decimal

from .models import TROY_OZ_TO_G, to_decimal, require_positive


def compare_divisibility(
    evaluation_a: dict,
    evaluation_b: dict,
) -> dict:
    """Compare delivered cost normalized per 100g of fine metal.

    Both evaluations must have complete delivered costs and contain the same metal.
    The cost difference is descriptive; it does not decide which format is preferable.
    """
    econ_a = evaluation_a["economics"]
    econ_b = evaluation_b["economics"]
    if econ_a["metal"] != econ_b["metal"]:
        raise ValueError("Divisibility comparison requires the same metal.")
    if not econ_a.get("delivered_cost_is_complete") or not econ_b.get(
        "delivered_cost_is_complete"
    ):
        raise ValueError("Both options need a complete delivered cost.")
    fine_g_a = Decimal(econ_a["total_fine_g"])
    fine_g_b = Decimal(econ_b["total_fine_g"])
    cost_a = Decimal(econ_a["delivered_cost_usd"])
    cost_b = Decimal(econ_b["delivered_cost_usd"]
    require_positive(fine_g_a, "option_a total_fine_g")
    require_positive(fine_g_b, "option_b total_fine_g")


    normalized_a = (cost_a / fine_g_a * Decimal("100")).quantize(Decimal("0.01"))
    normalized_b = (cost_b / fine_g_b * Decimal("100")).quantize(Decimal("0.01"))
    return {
        "metal": econ_a["metal"],
        "option_a": evaluation_a["sku_title"],
        "option_b": evaluation_b["sku_title"],
        "option_a_units": econ_a["quantity"],
        "option_b_units": econ_b["quantity"],
        "option_a_delivered_cost_per_100g_usd": format(normalized_a, "f"),
        "option_b_delivered_cost_per_100g_usd": format(normalized_b, "f"),
        "option_b_divisibility_cost_per_100g_usd": format(
            normalized_b - normalized_a, "f"
        ),
        "note": (
            "Normalized delivered cost only. Product recognition, packaging, "
            "authentication, and unit-level liquidity remain separate considerations."
        ),
    }
