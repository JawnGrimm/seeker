from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from .models import (
    AcquisitionRules, DealerEvidence, GateResult, ListingCandidate, TROY_OZ_TO_G,
)
from .tax import evaluate_sales_tax


def classify_evidence_status(
    listing: ListingCandidate, rules: AcquisitionRules, now: datetime,
) -> tuple[str, list[str]]:
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware.")
    notes: list[str] = []
    listing_age = Decimal(str((now - listing.listing_observed_at).total_seconds())) / Decimal("60")
    spot_age = Decimal(str((now - listing.spot_observed_at).total_seconds())) / Decimal("60")
    stale = False
    for label, age, limit in (
        ("Listing", listing_age, rules.max_listing_age_minutes),
        ("Spot", spot_age, rules.max_spot_age_minutes),
    ):
        if age < 0:
            stale = True
            notes.append(f"{label} observation timestamp is in the future.")
        elif age > limit:
            stale = True
            notes.append(f"{label} observation is {age:.0f} minutes old (limit {limit}).")
    skew = abs(listing_age - spot_age)
    if skew > rules.max_timestamp_skew_minutes:
        stale = True
        notes.append(f"Listing/spot timestamp skew is {skew:.0f} minutes.")
    if stale:
        return "STALE_UNVERIFIED", notes
    if listing.checkout_confirmed:
        return "VERIFIED", notes
    notes.append("Listing was observed but checkout/direct-quote confirmation is missing.")
    return "OBSERVED", notes


def _dealer_gate(listing: ListingCandidate, rules: AcquisitionRules) -> GateResult:
    dealer: DealerEvidence = listing.dealer
    status = "PASS"
    reasons: list[str] = []
    if dealer.counterfeit_reports_flag:
        status = "FAIL"
        reasons.append("A documented counterfeit/authenticity dispute flag is recorded.")
    if dealer.complaint_risk_flag == "HIGH":
        status = "FAIL"
        reasons.append(f"High complaint risk: {dealer.complaints_sample_note}")
    elif dealer.complaint_risk_flag == "ELEVATED" and status != "FAIL":
        status = "PENDING"
        reasons.append(f"Elevated fulfillment/service complaints: {dealer.complaints_sample_note}")
    else:
        has_basis = (
            dealer.complaint_sample_size is not None and dealer.complaint_sample_size > 0
            and bool(dealer.complaint_observation_period.strip())
            and bool(dealer.evidence_references)
        )
        if has_basis:
            reasons.append(
                f"LOW complaint-risk evidence (n={dealer.complaint_sample_size}; "
                f"period={dealer.complaint_observation_period}): {dealer.complaints_sample_note}"
            )
        else:
            status = "PENDING"
            reasons.append("LOW complaint-risk label lacks sample size, observation period, or source evidence.")
    if dealer.counterparty_type == "MARKETPLACE_INTERMEDIARY":
        protected = (
            dealer.seller_identity_verified
            and dealer.authentication_process_documented
            and dealer.buyer_protection_documented
        )
        if not protected and status != "FAIL":
            status = "PENDING"
            reasons.append("Marketplace requires documented seller identity, authentication process, and buyer protection.")
        elif protected:
            reasons.append("Marketplace seller identity, authentication and buyer protections are documented.")
    elif dealer.counterparty_type == "PRIVATE_SELLER":
        if status != "FAIL":
            status = "PENDING"
        reasons.append("Private seller requires transaction-specific identity, provenance, authentication and remedy verification.")
    else:
        reasons.append(f"Direct dealer: {dealer.observed_ship_behavior}")
    if not dealer.terms_confirmed_date:
        if status == "PASS":
            status = "PENDING"
        reasons.append("Dealer terms have no confirmation date.")
    if listing.inventory_state == "OUT_OF_STOCK":
        status = "FAIL"
        reasons.append("Item is out of stock.")
    elif listing.inventory_state == "PREORDER":
        if not rules.allow_preorder:
            status = "FAIL"
            reasons.append("Preorders are disallowed.")
        elif listing.est_ship_days is None or listing.est_ship_days > rules.max_preorder_days:
            if status == "PASS":
                status = "PENDING"
            reasons.append(f"Preorder ship window is missing or exceeds {rules.max_preorder_days} days.")
    elif listing.inventory_state in {"DELAYED", "UNCONFIRMED"}:
        if status == "PASS":
            status = "PENDING"
        reasons.append(f"Inventory state is {listing.inventory_state}.")
    return GateResult("3. Counterparty Reliability", status, tuple(reasons))


def evaluate_listing(
    listing: ListingCandidate,
    rules: Optional[AcquisitionRules] = None,
    now: Optional[datetime] = None,
) -> dict:
    rules = rules or AcquisitionRules()
    evaluated_at = now or datetime.now(timezone.utc)
    evidence_status, evidence_notes = classify_evidence_status(listing, rules, evaluated_at)

    total_fine_oz = listing.fine_troy_oz_per_unit * listing.quantity
    total_fine_g = total_fine_oz * TROY_OZ_TO_G
    fine_spot_value = total_fine_oz * listing.spot_price_usd_per_oz
    merchandise_subtotal = listing.unit_price_usd * listing.quantity
    pretax_delivered = merchandise_subtotal + listing.shipping_usd + listing.payment_fee_usd
    tax = evaluate_sales_tax(
        postal_code=listing.destination_zip, product_class=listing.product_class,
        taxable_base_usd=pretax_delivered,
    )
    tax_known = tax.classification == "EXEMPT" or tax.estimated_tax_usd is not None
    delivered_cost = pretax_delivered + (tax.estimated_tax_usd or Decimal("0")) if tax_known else None
    delivered_per_oz = delivered_cost / total_fine_oz if delivered_cost is not None else None
    pretax_premium_pct = (
        (pretax_delivered - fine_spot_value) / fine_spot_value * Decimal("100")
        if fine_spot_value > 0 else None
    )
    premium_pct = (
        (delivered_cost - fine_spot_value) / fine_spot_value * Decimal("100")
        if delivered_cost is not None and fine_spot_value > 0 else None
    )

    buyback_notes: list[str] = []
    usable_buyback = listing.dealer_buyback_per_unit_usd
    if usable_buyback is not None and listing.dealer_buyback_observed_at is not None:
        age = Decimal(str((evaluated_at - listing.dealer_buyback_observed_at).total_seconds())) / Decimal("60")
        if age < 0 or age > rules.max_buyback_age_minutes:
            usable_buyback = None
            buyback_notes.append(f"Buyback quote is stale or future-dated ({age:.0f} minutes).")
        else:
            buyback_notes.append(f"Buyback quote observed {age:.0f} minutes before evaluation.")
    buyback_total = usable_buyback * listing.quantity if usable_buyback is not None else None
    liquidation_gap = delivered_cost - buyback_total if delivered_cost is not None and buyback_total is not None else None
    liquidation_gap_pct = liquidation_gap / delivered_cost * Decimal("100") if liquidation_gap is not None and delivered_cost else None

    # Gate 1: Product integrity. A low price cannot override missing specifications.
    g1_status = "PASS"
    g1_reasons: list[str] = []
    for passed, reason in (
        (listing.integrity_verified_spec, "Verified weight/purity/mint specification is missing."),
        (listing.description_matches_product, "Listing description does not clearly match the product."),
        (listing.authenticity_path_clear, "No reliable independent authentication path is documented."),
    ):
        if not passed:
            g1_status = "FAIL"
            g1_reasons.append(reason)
    if listing.condition == "IMPAIRED" and not rules.allow_impaired_condition:
        g1_status = "FAIL"
        g1_reasons.append("Impaired condition is outside current acquisition rules.")
    elif listing.condition == "UNSPECIFIED" and g1_status == "PASS":
        g1_status = "PENDING"
        g1_reasons.append("Product condition is unspecified.")
    if g1_status == "PASS":
        g1_reasons.append("Product specification, description, condition and authentication path pass.")

    # Gate 2: Exact delivered economics; missing statutory rate remains pending, not zero.
    g2_status = "PASS"
    g2_reasons: list[str] = []
    ceiling = rules.max_premium_pct_by_class.get(listing.product_class)
    if ceiling is None:
        g2_status = "PENDING"
        g2_reasons.append(f"No premium ceiling is configured for {listing.product_class}.")
    elif pretax_premium_pct is not None and pretax_premium_pct > ceiling:
        # Tax can increase acquisition cost, never reduce this pre-tax lower bound.
        # Therefore an excessive pre-tax premium is already a conclusive failure.
        g2_status = "FAIL"
        g2_reasons.append(
            f"Pre-tax premium lower bound {pretax_premium_pct:.2f}% already exceeds "
            f"the {ceiling:.2f}% ceiling; destination tax cannot make it compliant."
        )
    elif delivered_cost is None:
        g2_status = "PENDING"
        g2_reasons.append(
            f"Pre-tax premium lower bound {pretax_premium_pct:.2f}% does not exceed "
            f"the {ceiling:.2f}% ceiling, but destination tax is unresolved; "
            "the final delivered premium cannot yet pass."
        )
    elif premium_pct is not None and premium_pct > ceiling:
        g2_status = "FAIL"
        g2_reasons.append(f"Delivered premium {premium_pct:.2f}% exceeds the {ceiling:.2f}% ceiling.")
    else:
        g2_reasons.append(f"Delivered premium {premium_pct:.2f}% is within the configured ceiling.")
    if tax.classification == "TAXABLE":
        g2_reasons.append("Product is not covered by the configured exemption; destination tax rate is required.")
    elif tax.classification == "REVIEW_REQUIRED" and not rules.allow_tax_review_items:
        if g2_status == "PASS":
            g2_status = "PENDING"
        g2_reasons.append(f"Tax classification requires review: {tax.statutory_ref}.")
    elif tax.classification == "EXEMPT":
        g2_reasons.append(f"Tax classified EXEMPT under {tax.statutory_ref}; no purchase threshold assumed.")
    g2_reasons.extend(buyback_notes)
    if liquidation_gap_pct is None:
        g2_reasons.append("No current comparable buyback quote; liquidation gap is unknown, not zero.")
    elif liquidation_gap < 0:
        if g2_status == "PASS":
            g2_status = "PENDING"
        g2_reasons.append("Buyback quote exceeds acquisition cost; verify quote scope, timing and executability.")
    elif liquidation_gap_pct > rules.max_dealer_spread_pct:
        g2_status = "FAIL"
        g2_reasons.append(f"Estimated immediate liquidation gap {liquidation_gap_pct:.2f}% exceeds configured ceiling.")
    else:
        g2_reasons.append(f"Estimated immediate liquidation gap is {liquidation_gap_pct:.2f}% of delivered cost.")
    if evidence_status == "STALE_UNVERIFIED":
        if g2_status == "PASS":
            g2_status = "PENDING"
        g2_reasons.append("Price or spot evidence is stale/unverified.")
    elif evidence_status == "OBSERVED" and rules.require_verified_checkout:
        if g2_status == "PASS":
            g2_status = "PENDING"
        g2_reasons.append("Checkout confirmation is required before a buying determination.")

    # Gate 3: Dealer execution and transaction protections.
    g3 = _dealer_gate(listing, rules)

    # Gate 4: Recognition/liquidity.
    ranks = {"TIER_1_GLOBAL": 1, "TIER_2_RECOGNIZED": 2, "TIER_3_NICHE": 3}
    g4_status = "PASS"
    g4_reasons: list[str] = []
    if ranks[listing.recognition_tier] > ranks[rules.min_recognition_tier]:
        g4_status = "FAIL"
        g4_reasons.append(f"Recognition tier {listing.recognition_tier} is below minimum {rules.min_recognition_tier}.")
    else:
        g4_reasons.append(f"Recognition tier {listing.recognition_tier} meets the configured minimum.")
    if listing.product_class == "foil_note":
        g4_status = "FAIL"
        g4_reasons.append("Foil notes are outside core-reserve recognition/liquidity requirements.")

    # Gate 5: Strategic fit. Relative metal ratios are deliberately not purchase signals.
    g5_status = "PASS" if listing.in_strategic_scope else "FAIL"
    g5_reasons = [listing.strategic_note]
    if rules.allowed_product_classes is not None and listing.product_class not in rules.allowed_product_classes:
        g5_status = "FAIL"
        g5_reasons.append(f"{listing.product_class} is outside the configured strategic scope.")

    gates = [
        GateResult("1. Product Integrity", g1_status, tuple(g1_reasons)),
        GateResult("2. Acquisition Economics", g2_status, tuple(g2_reasons)),
        g3,
        GateResult("4. Liquidity & Recognition", g4_status, tuple(g4_reasons)),
        GateResult("5. Strategic Context", g5_status, tuple(g5_reasons)),
    ]
    if any(g.status == "FAIL" for g in gates):
        determination = "OUTSIDE_BUYING_RULES"
    elif any(g.status == "PENDING" for g in gates):
        determination = "PENDING_VERIFICATION"
    else:
        determination = "WITHIN_BUYING_RULES"

    money = lambda value: format(value, "f") if value is not None else None
    return {
        "sku_title": listing.sku_title,
        "dealer": listing.dealer.name,
        "source": {"label": listing.source_label, "url": listing.source_url or None},
        "final_determination": determination,
        "evidence_status": evidence_status,
        "evidence_notes": evidence_notes,
        "timestamps": {
            "listing_observed_at": listing.listing_observed_at.isoformat(),
            "spot_observed_at": listing.spot_observed_at.isoformat(),
            "evaluated_at": evaluated_at.isoformat(),
        },
        "economics": {
            "metal": listing.metal,
            "quantity": listing.quantity,
            "total_fine_oz": money(total_fine_oz),
            "total_fine_g": money(total_fine_g),
            "spot_price_per_oz_usd": money(listing.spot_price_usd_per_oz),
            "fine_spot_value_usd": money(fine_spot_value),
            "merchandise_subtotal_usd": money(merchandise_subtotal),
            "shipping_usd": money(listing.shipping_usd),
            "payment_fee_usd": money(listing.payment_fee_usd),
            "pretax_delivered_usd": money(pretax_delivered),
            "destination_zip": tax.postal_code,
            "tax_jurisdiction": tax.jurisdiction,
            "tax_classification": tax.classification,
            "estimated_tax_rate": money(tax.estimated_tax_rate),
            "estimated_tax_usd": money(tax.estimated_tax_usd),
            "tax_reference": tax.statutory_ref,
            "tax_notes": tax.notes,
            "delivered_cost_usd": money(delivered_cost),
            "delivered_cost_is_complete": delivered_cost is not None,
            "delivered_per_fine_oz_usd": money(delivered_per_oz),
            "pre_tax_acquisition_premium_pct": money(pretax_premium_pct),
            "acquisition_premium_pct": money(premium_pct),
            "dealer_buyback_total_usd": money(buyback_total),
            "dealer_buyback_observed_at": listing.dealer_buyback_observed_at.isoformat() if usable_buyback is not None and listing.dealer_buyback_observed_at else None,
            "estimated_immediate_liquidation_gap_usd": money(liquidation_gap),
            "estimated_immediate_liquidation_gap_pct": money(liquidation_gap_pct),
        },
        "gates": [{"gate": gate.gate, "status": gate.status, "reasons": list(gate.reasons)} for gate in gates],
    }
