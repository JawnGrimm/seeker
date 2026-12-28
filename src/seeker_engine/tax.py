from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import re
from typing import Optional

from .models import ProductClass, TaxClassification, to_decimal, require_nonnegative


@dataclass(frozen=True)
class TaxRuleResult:
    postal_code: str
    jurisdiction: Optional[str]
    classification: TaxClassification
    estimated_tax_rate: Optional[Decimal]
    estimated_tax_usd: Optional[Decimal]
    statutory_ref: str
    effective_date: str
    notes: str


def evaluate_sales_tax(
    postal_code: str,
    product_class: ProductClass,
    taxable_base_usd: Decimal,
) -> TaxRuleResult:
    """Return a conservative unresolved result until a ZIP-based tax provider is configured.

    The core engine deliberately contains no state, city, county, or ZIP-specific
    tax assumptions. A future jurisdiction provider must resolve the destination
    ZIP and return dated, sourced product-specific tax treatment.
    """
    if not isinstance(postal_code, str):
        raise TypeError("postal_code must be a string so leading zeros are preserved.")
    normalized_zip = postal_code.strip()
    if not re.fullmatch(r"\d{5}(?:-\d{4})?", normalized_zip):
        raise ValueError("postal_code must be a 5-digit ZIP code or ZIP+4.")

    base = to_decimal(taxable_base_usd, "taxable_base_usd")
    require_nonnegative(base, "taxable_base_usd")

    return TaxRuleResult(
        postal_code=normalized_zip,
        jurisdiction=None,
        classification="REVIEW_REQUIRED",
        estimated_tax_rate=None,
        estimated_tax_usd=None,
        statutory_ref="NO_DESTINATION_TAX_PROVIDER_CONFIGURED",
        effective_date="N/A",
        notes=(
            f"Destination ZIP {normalized_zip} has not been resolved to a "
            "verified tax jurisdiction. No state or local tax rule is assumed. "
            "A ZIP-based jurisdiction lookup and current product-specific tax "
            "source are required before calculating a complete delivered cost."
        ),
    )
