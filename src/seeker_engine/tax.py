from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from .models import ProductClass, TaxClassification, to_decimal, require_nonnegative


@dataclass(frozen=True)
class TaxRuleResult:
    jurisdiction: str
    classification: TaxClassification
    estimated_tax_rate: Optional[Decimal]
    estimated_tax_usd: Optional[Decimal]
    statutory_ref: str
    effective_date: str
    notes: str


def evaluate_sales_tax(
    state: str,
    product_class: ProductClass,
    taxable_base_usd: Decimal,
    local_city: str = "",
) -> TaxRuleResult:
    """Classify tax treatment from configured law; never invent a local rate.

    Kansas treatment is intentionally narrow:
    - gold and silver coins are specifically exempt;
    - qualifying bullion bars/ingots and bullion medallions of the four
      listed precious metals are exempt;
    - platinum/palladium coins are sent for review rather than inferred;
    - non-exempt products require a separately sourced destination rate.
    """
    state_code = state.upper().strip()
    base = to_decimal(taxable_base_usd, "taxable_base_usd")
    require_nonnegative(base, "taxable_base_usd")
    locality = f"{local_city}, {state_code}" if local_city else state_code

    if state_code == "KS":
        statutory_ref = "K.S.A. 79-3606(mmmm); Kansas DOR Notice 19-02"
        effective_date = "2019-07-01"
        exempt_classes: set[str] = {
            "gold_coin",
            "silver_coin",
            "gold_bullion_bar",
            "silver_bullion_bar",
            "platinum_bullion_bar",
            "palladium_bullion_bar",
            "medallion_bullion",
        }
        if product_class in exempt_classes:
            return TaxRuleResult(
                jurisdiction=locality,
                classification="EXEMPT",
                estimated_tax_rate=Decimal("0"),
                estimated_tax_usd=Decimal("0"),
                statutory_ref=statutory_ref,
                effective_date=effective_date,
                notes=(
                    "Qualifying Kansas precious-metal coin/bullion category. "
                    "No $1,000 purchase threshold is applied. Verify that the "
                    "specific item meets the statutory product definition."
                ),
            )
        if product_class in {"platinum_coin", "palladium_coin", "foil_note"}:
            return TaxRuleResult(
                jurisdiction=locality,
                classification="REVIEW_REQUIRED",
                estimated_tax_rate=None,
                estimated_tax_usd=None,
                statutory_ref=statutory_ref,
                effective_date=effective_date,
                notes=(
                    "Do not infer exemption from the Kansas coin exemption for "
                    "platinum/palladium coins, or from bullion treatment for foil notes. "
                    "Obtain product-specific classification."
                ),
            )
        return TaxRuleResult(
            jurisdiction=locality,
            classification="TAXABLE",
            estimated_tax_rate=None,
            estimated_tax_usd=None,
            statutory_ref=statutory_ref,
            effective_date=effective_date,
            notes=(
                "No precious-metal exemption is assumed for this product class. "
                "A current destination-specific rate and taxable-base rule are required; "
                "the engine will not substitute a hard-coded Wichita rate."
            ),
        )

    return TaxRuleResult(
        jurisdiction:locality,
        classification="REVIEW_REQUIRED",
        estimated_tax_rate=None,
        estimated_tax_usd=None,
        statutory_ref="UNCONFIGURED_JURISDICTION",
        effective_date="N/A",
        notes=(
            f"Tax rules for '{state_code}' are not configured. Verify primary "
            "state and local sources before relying on a delivered-cost comparison."
        ),
    )
