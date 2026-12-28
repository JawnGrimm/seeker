import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from seeker_engine import (
    AcquisitionRules, AccumulationPlanner, DealerEvidence, EvidenceReference,
    ListingCandidate, compare_divisibility, evaluate_listing, evaluate_sales_tax,
    to_decimal,
)

NOW = datetime(2026, 12, 27, 18, 0, tzinfo=timezone.utc)
D = Decimal


def evidence(**overrides):
    values = dict(
        name="Example Bullion", counterparty_type="DIRECT_DEALER",
        free_shipping_threshold_usd=D("199"), payment_methods=("eCheck", "Wire"),
        data_requirements_note="Example payment terms", advertised_ship_days="1-3 business days",
        observed_ship_behavior="No independent fulfillment history loaded",
        complaints_sample_note="Illustrative sample", complaint_risk_flag="LOW",
        counterfeit_reports_flag=False, published_buyback_terms="Not supplied",
        terms_confirmed_date="2026-12-27", complaint_sample_size=100,
        complaint_observation_period="prior 12 months",
        evidence_references=(EvidenceReference(
            "test fixture", "https://example.invalid/evidence", NOW, "test"
        ),),
    )
    values.update(overrides)
    return DealerEvidence(**values)


def listing(**overrides):
    values = dict(
        sku_title="Example 1/4 oz gold coin", product_class="gold_coin", metal="gold",
        fine_troy_oz_per_unit=D("0.25"), quantity=1, unit_price_usd=D("950"),
        shipping_usd=D("0"), payment_fee_usd=D("0"), payment_method="eCheck",
        condition="BU_INTACT", recognition_tier="TIER_1_GLOBAL",
        integrity_verified_spec=True, description_matches_product=True,
        authenticity_path_clear=True, inventory_state="IN_STOCK", est_ship_days=2,
        dealer_buyback_per_unit_usd=None, dealer_buyback_observed_at=None,
        spot_price_usd_per_oz=D("3600"), listing_observed_at=NOW,
        spot_observed_at=NOW, checkout_confirmed=True, dealer=evidence(),
        destination_zip="67202",
        source_label="unit-test", source_url="https://example.invalid/listing",
    )
    values.update(overrides)
    return ListingCandidate(**values)


class InputValidationTests(unittest.TestCase):
    def test_float_money_is_rejected(self):
        with self.assertRaises(TypeError):
            to_decimal(1.1, "price")

    def test_boolean_quantity_is_rejected(self):
        with self.assertRaises(TypeError):
            listing(quantity=True)

    def test_zero_fine_weight_is_rejected(self):
        with self.assertRaises(ValueError):
            listing(fine_troy_oz_per_unit=D("0"))

    def test_product_class_metal_mismatch_is_rejected(self):
        with self.assertRaises(ValueError):
            listing(metal="silver")

    def test_naive_observation_timestamp_is_rejected(self):
        with self.assertRaises(ValueError):
            listing(listing_observed_at=datetime(2026, 12, 27, 18, 0))


class TaxTests(unittest.TestCase):
    def test_zip_tax_resolution_is_pending_without_provider(self):
        result = evaluate_sales_tax("67202", "gold_coin", D("10"))
        self.assertEqual(result.postal_code, "67202")
        self.assertIsNone(result.jurisdiction)
        self.assertEqual(result.classification, "REVIEW_REQUIRED")
        self.assertIsNone(result.estimated_tax_usd)

    def test_leading_zero_zip_is_preserved(self):
        result = evaluate_sales_tax("00501", "silver_coin", D("10"))
        self.assertEqual(result.postal_code, "00501")

    def test_zip_plus_four_is_accepted(self):
        result = evaluate_sales_tax("00501-1234", "gold_coin", D("10"))
        self.assertEqual(result.postal_code, "00501-1234")

    def test_invalid_zip_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_sales_tax("Wichita", "gold_coin", D("10"))

    def test_non_string_zip_is_rejected(self):
        with self.assertRaises(TypeError):
            evaluate_sales_tax(501, "gold_coin", D("10"))

