from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal, Mapping, Optional
import re

TROY_OZ_TO_G = Decimal("31.1034768")
MoneyLike = Decimal | str | int
ProductClass = Literal[
    "gold_coin", "silver_coin", "gold_bullion_bar", "silver_bullion_bar",
    "platinum_bullion_bar", "palladium_bullion_bar", "platinum_coin",
    "palladium_coin", "medallion_bullion", "jewelry", "accessory", "foil_note",
]
Metal = Literal["gold", "silver", "platinum", "palladium"]
TaxClassification = Literal["EXEMPT", "TAXABLE", "REVIEW_REQUIRED"]
CounterpartyType = Literal["DIRECT_DEALER", "MARKETPLACE_INTERMEDIARY", "PRIVATE_SELLER"]
RiskFlag = Literal["LOW", "ELEVATED", "HIGH"]
Condition = Literal["BU_INTACT", "CIRCULATED_NORMAL", "IMPAIRED", "UNSPECIFIED"]
RecognitionTier = Literal["TIER_1_GLOBAL", "TIER_2_RECOGNIZED", "TIER_3_NICHE"]
InventoryState = Literal["IN_STOCK", "PREORDER", "DELAYED", "UNCONFIRMED", "OUT_OF_STOCK"]


def to_decimal(value: MoneyLike, field_name: str) -> Decimal:
    """Convert exact decimal input; floats and booleans are deliberately rejected."""
    if isinstance(value, (bool, float)) or not isinstance(value, (Decimal, str, int)):
        raise TypeError(f"{field_name} must be Decimal, str, or int; float is not accepted.")
    try:
        result = value if isinstance(value, Decimal) else Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{field_name} must be a valid decimal.") from exc
    if not result.is_finite():
        raise ValueError(f"{field_name} must be finite.")
    return result


def require_nonnegative(value: Decimal, field_name: str) -> None:
    if value < 0:
        raise ValueError(f"{field_name} cannot be negative.")


def require_positive(value: Decimal, field_name: str) -> None:
    if value <= 0:
        raise ValueError(f"{field_name} must be greater than zero.")


def require_aware_datetime(value: datetime, field_name: str) -> None:
    if not isinstance(value, datetime):
        raise TypeError(f"{field_name} must be a datetime.")
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field_name} must be timezone-aware.")


@dataclass(frozen=True)
class EvidenceReference:
    source_name: str
    source_url: str
    observed_at: datetime
    evidence_type: str
    note: str = ""

    def __post_init__(self) -> None:
        for name in ("source_name", "source_url", "evidence_type"):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} cannot be blank.")
        require_aware_datetime(self.observed_at, "EvidenceReference.observed_at")


@dataclass(frozen=True)
class DealerEvidence:
    name: str
    counterparty_type: CounterpartyType
    free_shipping_threshold_usd: Optional[Decimal] = None
    payment_methods: tuple[str, ...] = ()
    data_requirements_note: str = ""
    advertised_ship_days: str = ""
    observed_ship_behavior: str = ""
    complaints_sample_note: str = ""
    complaint_risk_flag: RiskFlag = "LOW"
    counterfeit_reports_flag: bool = False
    published_buyback_terms: str = ""
    terms_confirmed_date: str = ""
    evidence_references: tuple[EvidenceReference, ...] = ()
    complaint_sample_size: Optional[int] = None
    complaint_observation_period: str = ""
    seller_identity_verified: bool = False
    authentication_process_documented: bool = False
    buyer_protection_documented: bool = False

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Dealer name cannot be blank.")
        if self.counterparty_type not in ("DIRECT_DEALER", "MARKETPLACE_INTERMEDIARY", "PRIVATE_SELLER"):
            raise ValueError("Unsupported counterparty_type.")
        if self.complaint_risk_flag not in ("LOW", "ELEVATED", "HIGH"):
            raise ValueError("Unsupported complaint_risk_flag.")
        for flag in (
            "counterfeit_reports_flag", "seller_identity_verified",
            "authentication_process_documented", "buyer_protection_documented",
        ):
            if not isinstance(getattr(self, flag), bool):
                raise TypeError(f"{flag} must be boolean.")
        if self.terms_confirmed_date:
            try:
                date.fromisoformat(self.terms_confirmed_date)
            except ValueError as exc:
                raise ValueError("terms_confirmed_date must be YYYY-MM-DD or blank.") from exc
        if self.free_shipping_threshold_usd is not None:
            threshold = to_decimal(self.free_shipping_threshold_usd, "free_shipping_threshold_usd")
            require_nonnegative(threshold, "free_shipping_threshold_usd")
            object.__setattr__(self, "free_shipping_threshold_usd", threshold)
        if self.complaint_sample_size is not None and (
            isinstance(self.complaint_sample_size, bool)
            or not isinstance(self.complaint_sample_size, int)
            or self.complaint_sample_size < 0
        ):
            raise ValueError("complaint_sample_size must be a nonnegative integer.")
        object.__setattr__(self, "payment_methods", tuple(self.payment_methods))
        object.__setattr__(self, "evidence_references", tuple(self.evidence_references))
        if not all(isinstance(x, str) and x.strip() for x in self.payment_methods):
            raise ValueError("payment_methods must contain nonblank strings.")
        if not all(isinstance(x, EvidenceReference) for x in self.evidence_references):
            raise TypeError("evidence_references must contain EvidenceReference objects.")


@dataclass(frozen=True)
class AcquisitionRules:
    max_premium_pct_by_class: Mapping[ProductClass, Decimal] = field(default_factory=lambda: {
        "gold_bullion_bar": Decimal("3"), "gold_coin": Decimal("6"),
        "silver_bullion_bar": Decimal("8"), "silver_coin": Decimal("9"),
        "platinum_bullion_bar": Decimal("6"), "platinum_coin": Decimal("7"),
        "palladium_bullion_bar": Decimal("7"), "palladium_coin": Decimal("8"),
        "medallion_bullion": Decimal("4"), "jewelry": Decimal("12"),
        "accessory": Decimal("0"), "foil_note": Decimal("15"),
    })
    max_dealer_spread_pct: Decimal = Decimal("8")
    max_listing_age_minutes: int = 120
    max_spot_age_minutes: int = 60
    max_timestamp_skew_minutes: int = 60
    max_buyback_age_minutes: int = 1440
    require_verified_checkout: bool = True
    allow_preorder: bool = True
    max_preorder_days: int = 14
    allow_tax_review_items: bool = False
    allow_impaired_condition: bool = False
    min_recognition_tier: RecognitionTier = "TIER_2_RECOGNIZED"
    allowed_product_classes: Optional[frozenset[ProductClass]] = None

    def __post_init__(self) -> None:
        limits = {}
        for key, raw in self.max_premium_pct_by_class.items():
            value = to_decimal(raw, f"premium ceiling for {key}")
            require_nonnegative(value, f"premium ceiling for {key}")
            limits[key] = value
        object.__setattr__(self, "max_premium_pct_by_class", limits)
        spread = to_decimal(self.max_dealer_spread_pct, "max_dealer_spread_pct")
        require_nonnegative(spread, "max_dealer_spread_pct")
        object.__setattr__(self, "max_dealer_spread_pct", spread)
        for name in (
            "max_listing_age_minutes", "max_spot_age_minutes",
            "max_timestamp_skew_minutes", "max_buyback_age_minutes", "max_preorder_days",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{name} must be a nonnegative integer.")
        if self.min_recognition_tier not in ("TIER_1_GLOBAL", "TIER_2_RECOGNIZED", "TIER_3_NICHE"):
            raise ValueError("Unsupported min_recognition_tier.")
        if self.allowed_product_classes is not None:
            object.__setattr__(self, "allowed_product_classes", frozenset(self.allowed_product_classes))


@dataclass(frozen=True)
class ListingCandidate:
    sku_title: str
    product_class: ProductClass
    metal: Metal
    fine_troy_oz_per_unit: Decimal
    quantity: int
    unit_price_usd: Decimal
    shipping_usd: Decimal
    payment_fee_usd: Decimal
    payment_method: str
    condition: Condition
    recognition_tier: RecognitionTier
    integrity_verified_spec: bool
    description_matches_product: bool
    authenticity_path_clear: bool
    inventory_state: InventoryState
    est_ship_days: Optional[int]
    dealer_buyback_per_unit_usd: Optional[Decimal]
    dealer_buyback_observed_at: Optional[datetime]
    spot_price_usd_per_oz: Decimal
    listing_observed_at: datetime
    spot_observed_at: datetime
    checkout_confirmed: bool
    dealer: DealerEvidence
    destination_zip: str
    in_strategic_scope: bool = True
    strategic_note: str = "Matches indefinite accumulation objective."
    source_label: str = "manual_input"
    source_url: str = ""

    def __post_init__(self) -> None:
        if not self.sku_title.strip() or not self.payment_method.strip():
            raise ValueError("sku_title and payment_method cannot be blank.")
        product_to_metal = {
            "gold_coin": "gold", "gold_bullion_bar": "gold",
            "silver_coin": "silver", "silver_bullion_bar": "silver",
            "platinum_coin": "platinum", "platinum_bullion_bar": "platinum",
            "palladium_coin": "palladium", "palladium_bullion_bar": "palladium",
        }
        if self.product_class not in {
            "gold_coin", "silver_coin", "gold_bullion_bar", "silver_bullion_bar",
            "platinum_coin", "platinum_bullion_bar", "palladium_coin",
            "palladium_bullion_bar", "medallion_bullion", "jewelry", "accessory", "foil_note",
        }:
            raise ValueError("Unsupported product_class.")
        expected = product_to_metal.get(self.product_class)
        if expected is not None and self.metal != expected:
            raise ValueError(f"product_class '{self.product_class}' conflicts with metal '{self.metal}'.")
        if self.metal not in ("gold", "silver", "platinum", "palladium"):
            raise ValueError("Unsupported metal.")
        for name in (
            "integrity_verified_spec", "description_matches_product",
            "authenticity_path_clear", "checkout_confirmed", "in_strategic_scope",
        ):
            if not isinstance(getattr(self, name), bool):
                raise TypeError(f"{name} must be boolean.")
        for name in (
            "condition", "recognition_tier", "inventory_state",
        ):
            allowed = {
                "condition": {"BU_INTACT", "CIRCULATED_NORMAL", "IMPAIRED", "UNSPECIFIED"},
                "recognition_tier": {"TIER_1_GLOBAL", "TIER_2_RECOGNIZED", "TIER_3_NICHE"},
                "inventory_state": {"IN_STOCK", "PREORDER", "DELAYED", "UNCONFIRMED", "OUT_OF_STOCK"},
            }[name]
            if getattr(self, name) not in allowed:
                raise ValueError(f"Unsupported {name}: {getattr(self, name)!r}.")
        if isinstance(self.quantity, bool) or not isinstance(self.quantity, int):
            raise TypeError("quantity must be an integer.")
        if self.quantity <= 0:
            raise ValueError("quantity must be greater than zero.")
        for name in (
            "fine_troy_oz_per_unit", "unit_price_usd", "shipping_usd",
            "payment_fee_usd", "spot_price_usd_per_oz",
        ):
            value = to_decimal(getattr(self, name), name)
            object.__setattr__(self, name, value)
            require_positive(value, name) if name in (
                "fine_troy_oz_per_unit", "spot_price_usd_per_oz"
            ) else require_nonnegative(value, name)
        if self.dealer_buyback_per_unit_usd is not None:
            buyback = to_decimal(self.dealer_buyback_per_unit_usd, "dealer_buyback_per_unit_usd")
            require_nonnegative(buyback, "dealer_buyback_per_unit_usd")
            object.__setattr__(self, "dealer_buyback_per_unit_usd", buyback)
            if self.dealer_buyback_observed_at is None:
                raise ValueError("A buyback quote requires its own observation timestamp.")
        elif self.dealer_buyback_observed_at is not None:
            raise ValueError("A buyback timestamp cannot exist without a quote.")
        if self.dealer_buyback_observed_at is not None:
            require_aware_datetime(self.dealer_buyback_observed_at, "dealer_buyback_observed_at")
        require_aware_datetime(self.listing_observed_at, "listing_observed_at")
        require_aware_datetime(self.spot_observed_at, "spot_observed_at")
        if self.est_ship_days is not None and (
            isinstance(self.est_ship_days, bool) or not isinstance(self.est_ship_days, int) or self.est_ship_days < 0
        ):
            raise ValueError("est_ship_days must be a nonnegative integer or None.")
        if not isinstance(self.destination_zip, str):
            raise TypeError("destination_zip must be a string so leading zeros are preserved.")
        if not re.fullmatch(r"\\d{5}(?:-\\d{4})?", self.destination_zip.strip()):
            raise ValueError("destination_zip must be a 5-digit ZIP code or ZIP+4.")
        object.__setattr__(self, "destination_zip", self.destination_zip.strip())
        if not self.source_label.strip():
            raise ValueError("source_label cannot be blank.")


@dataclass(frozen=True)
class GateResult:
    gate: str
    status: Literal["PASS", "PENDING", "FAIL"]
    reasons: tuple[str, ...]
