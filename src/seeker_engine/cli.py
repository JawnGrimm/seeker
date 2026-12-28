"""Interactive, manual-only SEEKER listing intake and report output."""

from __future__ import annotations

import argparse
import json
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from .evaluator import evaluate_listing
from .models import (
    AcquisitionRules,
    DealerEvidence,
    EvidenceReference,
    ListingCandidate,
)

InputFn = Callable[[str], str]
OutputFn = Callable[[str], None]

PRODUCT_CLASSES = (
    "gold_coin", "silver_coin", "gold_bullion_bar", "silver_bullion_bar",
    "platinum_bullion_bar", "palladium_bullion_bar", "platinum_coin",
    "palladium_coin", "medallion_bullion", "jewelry", "accessory", "foil_note",
)
METALS = ("gold", "silver", "platinum", "palladium")
CONDITIONS = ("BU_INTACT", "CIRCULATED_NORMAL", "IMPAIRED", "UNSPECIFIED")
RECOGNITION = ("TIER_1_GLOBAL", "TIER_2_RECOGNIZED", "TIER_3_NICHE")
INVENTORY = ("IN_STOCK", "PREORDER", "DELAYED", "UNCONFIRMED", "OUT_OF_STOCK")
COUNTERPARTIES = ("DIRECT_DEALER", "MARKETPLACE_INTERMEDIARY", "PRIVATE_SELLER")
RISK_FLAGS = ("LOW", "ELEVATED", "HIGH")


def _ask(prompt: str, input_fn: InputFn) -> str:
    return input_fn(prompt).strip()


def _required(prompt: str, input_fn: InputFn) -> str:
    while True:
        value = _ask(prompt, input_fn)
        if value:
            return value
        print("A value is required.")


def _choice(prompt: str, choices: tuple[str, ...], input_fn: InputFn) -> str:
    while True:
        print("  " + " | ".join(choices))
        value = _required(prompt, input_fn).upper()
        if value.isdigit() and 1 <= int(value) <= len(choices):
            return choices[int(value) - 1]
        if value in choices:
            return value
        print("Choose one of the listed values.")


def _yes_no(prompt: str, input_fn: InputFn, default: bool = False) -> bool:
    suffix = " [Y/n]: " if default else " [y/N]: "
    while True:
        value = _ask(prompt + suffix, input_fn).lower()
        if not value:
            return default
        if value in ("y", "yes"):
            return True
        if value in ("n", "no"):
            return False
        print("Enter yes or no.")


def _decimal(prompt: str, input_fn: InputFn, *, optional: bool = False) -> Decimal | None:
    while True:
        value = _ask(prompt + (" [optional]: " if optional else ": "), input_fn)
        if optional and not value:
            return None
        try:
            result = Decimal(value)
            if not result.is_finite():
                raise InvalidOperation
            return result
        except (InvalidOperation, ValueError):
            print("Enter an exact decimal value (for example, 1234.56). Do not use commas or a dollar sign.")


def _integer(prompt: str, input_fn: InputFn, *, optional: bool = False) -> int | None:
    while True:
        value = _ask(prompt + (" [optional]: " if optional else ": "), input_fn)
        if optional and not value:
            return None
        try:
            return int(value)
        except ValueError:
            print("Enter a whole number.")


def parse_timestamp(value: str) -> datetime:
    """Parse ISO-8601 and require an explicit UTC offset."""
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Timestamp must include a UTC offset, such as 2026-12-28T10:30:00-06:00.")
    return parsed


def _timestamp(prompt: str, input_fn: InputFn) -> datetime:
    while True:
        value = _required(prompt + " (ISO-8601 with UTC offset): ", input_fn)
        try:
            return parse_timestamp(value)
        except ValueError as exc:
            print(str(exc))


def _optional_url(prompt: str, input_fn: InputFn) -> str:
    while True:
        value = _ask(prompt + " [optional]: ", input_fn)
        if not value:
            return ""
        parsed = urlparse(value)
        if parsed.scheme in ("http", "https") and parsed.netloc:
            return value
        print("Enter a complete http:// or https:// URL, or leave blank.")


def collect_listing(input_fn: InputFn = input, output_fn: OutputFn = print) -> ListingCandidate:
    """Collect facts supplied by the user; never invent missing quote/evidence values."""
    output_fn("\nSEEKER — Manual Listing Intake")
    output_fn("Enter the facts shown by the listing, dealer, checkout, and cited sources.")
    output_fn("Unknown facts should be left optional or answered No; they will remain pending.")

    sku_title = _required("Product / listing title: ", input_fn)
    product_class = _choice("Product class: ", PRODUCT_CLASSES, input_fn)
    metal = _choice("Metal: ", METALS, input_fn)
    fine_weight = _decimal("Fine troy ounces per unit", input_fn)
    quantity = _integer("Quantity", input_fn)
    unit_price = _decimal("Unit price in USD", input_fn)
    shipping = _decimal("Quoted shipping in USD (enter 0 only if confirmed)", input_fn)
    payment_fee = _decimal("Payment-method fee in USD (enter 0 only if confirmed)", input_fn)
    payment_method = _required("Payment method used for this quote: ", input_fn)
    condition = _choice("Condition: ", CONDITIONS, input_fn)
    recognition = _choice("Recognition tier: ", RECOGNITION, input_fn)
    integrity = _yes_no("Is the weight/purity/mint specification independently verified?", input_fn)
    description_match = _yes_no("Does the listing description clearly match the product?", input_fn)
    authenticity_path = _yes_no("Is a reliable independent authentication path documented?", input_fn)
    inventory = _choice("Inventory state: ", INVENTORY, input_fn)
    ship_days = _integer("Estimated ship days (blank if unknown)", input_fn, optional=True)

    output_fn("\nDealer / counterparty evidence")
    dealer_name = _required("Dealer or seller name: ", input_fn)
    counterparty = _choice("Counterparty type: ", COUNTERPARTIES, input_fn)
    free_shipping_threshold = _decimal("Published free-shipping threshold in USD", input_fn, optional=True)
    payment_methods_text = _ask("Dealer-listed payment methods, comma-separated [optional]: ", input_fn)
    data_note = _ask("Payment/data requirements note [optional]: ", input_fn)
    advertised_ship_days = _ask("Advertised shipping window [optional]: ", input_fn)
    observed_ship_behavior = _ask("Observed fulfillment history (do not infer from advertising) [optional]: ", input_fn)
    complaints_note = _ask("Complaint sample / finding note [optional]: ", input_fn)
    complaint_risk = _choice("Complaint risk label: ", RISK_FLAGS, input_fn)
    sample_size = _integer("Complaint sample size (blank if unknown)", input_fn, optional=True)
    sample_period = _ask("Complaint observation period [optional]: ", input_fn)
    counterfeit_flag = _yes_no("Is a documented counterfeit/authenticity dispute flag present?", input_fn)
    buyback_terms = _ask("Published buyback terms [optional]: ", input_fn)
    terms_date = _ask("Date dealer terms were last confirmed (YYYY-MM-DD; blank if unknown): ", input_fn)
    if terms_date:
        try:
            date.fromisoformat(terms_date)
        except ValueError as exc:
            raise ValueError("Dealer terms date must use YYYY-MM-DD.") from exc

    identity_verified = _yes_no("For a marketplace/private seller: is seller identity verified?", input_fn)
    authentication_documented = _yes_no("Is the seller's authentication process documented?", input_fn)
    buyer_protection = _yes_no("Are buyer protections documented?", input_fn)

    evidence_references: tuple[EvidenceReference, ...] = ()
    evidence_name = _ask("Dealer evidence source name [optional]: ", input_fn)
    if evidence_name:
        evidence_url = _optional_url("Dealer evidence source URL", input_fn)
        if evidence_url:
            evidence_type = _required("Evidence type (terms, complaints, fulfillment, etc.): ", input_fn)
            evidence_time = _timestamp("When was this source observed", input_fn)
            evidence_references = (
                EvidenceReference(evidence_name, evidence_url, evidence_time, evidence_type),
            )

    dealer = DealerEvidence(
        name=dealer_name,
        counterparty_type=counterparty,
        free_shipping_threshold_usd=free_shipping_threshold,
        payment_methods=tuple(x.strip() for x in payment_methods_text.split(",") if x.strip()),
        data_requirements_note=data_note,
        advertised_ship_days=advertised_ship_days,
        observed_ship_behavior=observed_ship_behavior,
        complaints_sample_note=complaints_note,
        complaint_risk_flag=complaint_risk,
        counterfeit_reports_flag=counterfeit_flag,
        published_buyback_terms=buyback_terms,
        terms_confirmed_date=terms_date,
        evidence_references=evidence_references,
        complaint_sample_size=sample_size,
        complaint_observation_period=sample_period,
        seller_identity_verified=identity_verified,
        authentication_process_documented=authentication_documented,
        buyer_protection_documented=buyer_protection,
    )

    output_fn("\nMarket and destination facts")
    spot = _decimal("Spot price per troy ounce in USD", input_fn)
    listing_time = _timestamp("When was this listing/checkout quote observed", input_fn)
    spot_time = _timestamp("When was this spot price observed", input_fn)
    checkout_confirmed = _yes_no("Was the price confirmed at checkout or by a direct quote?", input_fn)
    buyback = _decimal("Current dealer buyback quote per unit in USD", input_fn, optional=True)
    buyback_time = _timestamp("When was the buyback quote observed", input_fn) if buyback is not None else None
    destination_zip = _required("Destination ZIP or ZIP+4: ", input_fn)
    source_url = _optional_url("Listing URL", input_fn)
    strategic_scope = _yes_no("Is this product within your configured strategic scope?", input_fn, default=True)
    strategic_note = _ask("Strategic-fit note [optional]: ", input_fn) or (
        "Matches configured strategic scope." if strategic_scope else "Outside configured strategic scope."
    )

    return ListingCandidate(
        sku_title=sku_title,
        product_class=product_class,
        metal=metal,
        fine_troy_oz_per_unit=fine_weight,
        quantity=quantity,
        unit_price_usd=unit_price,
        shipping_usd=shipping,
        payment_fee_usd=payment_fee,
        payment_method=payment_method,
        condition=condition,
        recognition_tier=recognition,
        integrity_verified_spec=integrity,
        description_matches_product=description_match,
        authenticity_path_clear=authenticity_path,
        inventory_state=inventory,
        est_ship_days=ship_days,
        dealer_buyback_per_unit_usd=buyback,
        dealer_buyback_observed_at=buyback_time,
        spot_price_usd_per_oz=spot,
        listing_observed_at=listing_time,
        spot_observed_at=spot_time,
        checkout_confirmed=checkout_confirmed,
        dealer=dealer,
        destination_zip=destination_zip,
        in_strategic_scope=strategic_scope,
        strategic_note=strategic_note,
        source_label="manual_input",
        source_url=source_url,
    )


def render_report(result: dict) -> str:
    economics = result["economics"]
    lines = [
        "",
        "=" * 68,
        "SEEKER — ACQUISITION EVALUATION",
        "=" * 68,
        f"Product: {result['sku_title']}",
        f"Dealer:  {result['dealer']}",
        f"Determination: {result['final_determination']}",
        f"Evidence status: {result['evidence_status']}",
        "",
        "ECONOMICS",
    ]
    fields = (
        ("Fine metal", f"{economics['total_fine_oz']} ozt / {economics['total_fine_g']} g"),
        ("Spot value", economics["fine_spot_value_usd"]),
        ("Merchandise", economics["merchandise_subtotal_usd"]),
        ("Shipping", economics["shipping_usd"]),
        ("Payment fee", economics["payment_fee_usd"]),
        ("Pre-tax delivered", economics["pretax_delivered_usd"]),
        ("Destination ZIP", economics["destination_zip"]),
        ("Tax status", economics["tax_classification"]),
        ("Tax jurisdiction", economics["tax_jurisdiction"] or "UNRESOLVED"),
        ("Delivered cost", economics["delivered_cost_usd"] or "INCOMPLETE — tax unresolved"),
        ("Pre-tax premium", economics["pre_tax_acquisition_premium_pct"] + "%" if economics["pre_tax_acquisition_premium_pct"] is not None else "Unknown"),
        ("Final premium", economics["acquisition_premium_pct"] + "%" if economics["acquisition_premium_pct"] is not None else "UNRESOLVED"),
        ("Buyback total", economics["dealer_buyback_total_usd"] or "Not supplied"),
        ("Immediate liquidation gap", economics["estimated_immediate_liquidation_gap_pct"] + "%" if economics["estimated_immediate_liquidation_gap_pct"] is not None else "Unknown"),
    )
    lines.extend(f"{label:28} {value}" for label, value in fields)
    lines.extend(("", "GATE REVIEW"))
    for gate in result["gates"]:
        lines.append(f"[{gate['status']}] {gate['gate']}")
        lines.extend(f"  - {reason}" for reason in gate["reasons"])
    if result["evidence_notes"]:
        lines.extend(("", "EVIDENCE NOTES"))
        lines.extend(f"- {note}" for note in result["evidence_notes"])
    lines.extend((
        "",
        "IMPORTANT",
        "This is an evaluation of manually entered facts, not a live quote or purchase instruction.",
        "Unknown tax, missing buyback evidence, and unverified facts are not treated as zero or as confirmed.",
        "=" * 68,
    ))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="seeker",
        description="Manually enter and evaluate one physical precious-metals listing.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional path for a machine-readable JSON evaluation report.",
    )
    args = parser.parse_args(argv)

    try:
        listing = collect_listing()
        result = evaluate_listing(listing, rules=AcquisitionRules())
    except (ValueError, TypeError) as exc:
        print(f"\nInput could not be evaluated: {exc}")
        return 2

    print(render_report(result))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"\nJSON report written to: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
