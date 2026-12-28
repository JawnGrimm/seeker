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


class EvaluationTests(unittest.TestCase):
    def test_unresolved_destination_zip_prevents_false_tax_exemption(self):
        result = evaluate_listing(listing(), now=NOW)
        self.assertEqual(result["final_determination"], "PENDING_VERIFICATION")
        self.assertEqual(result["economics"]["tax_classification"], "REVIEW_REQUIRED")
        self.assertEqual(result["economics"]["destination_zip"], "67202")
        self.assertIsNone(result["economics"]["delivered_cost_usd"])

    def test_integrity_failure_cannot_be_overridden_by_price(self):
        result = evaluate_listing(listing(integrity_verified_spec=False), now=NOW)
        self.assertEqual(result["final_determination"], "OUTSIDE_BUYING_RULES")
        self.assertEqual(result["gates"][0]["status"], "FAIL")

    def test_excessive_premium_fails(self):
        result = evaluate_listing(listing(unit_price_usd=D("1000")), now=NOW)
        self.assertEqual(result["gates"][1]["status"], "FAIL")

    def test_stale_listing_is_pending(self):
        result = evaluate_listing(
            listing(listing_observed_at=NOW - timedelta(hours=5)), now=NOW
        )
        self.assertEqual(result["evidence_status"], "STALE_UNVERIFIED")
        self.assertEqual(result["final_determination"], "PENDING_VERIFICATION")

    def test_future_spot_observation_is_stale(self):
        result = evaluate_listing(
            listing(spot_observed_at=NOW + timedelta(minutes=1)), now=NOW
        )
        self.assertEqual(result["evidence_status"], "STALE_UNVERIFIED")

    def test_unknown_tax_rate_prevents_false_all_in_price(self):
        result = evaluate_listing(
            listing(product_class="jewelry", metal="gold"), now=NOW
        )
        self.assertFalse(result["economics"]["delivered_cost_is_complete"])
        self.assertIsNone(result["economics"]["delivered_cost_usd"])
        self.assertEqual(result["final_determination"], "PENDING_VERIFICATION")

    def test_low_complaint_label_without_evidence_is_pending(self):
        result = evaluate_listing(
            listing(dealer=evidence(complaint_sample_size=None, evidence_references=())),
            now=NOW,
        )
        self.assertEqual(result["gates"][2]["status"], "PENDING")

    def test_marketplace_requires_identity_authentication_and_buyer_protection(self):
        result = evaluate_listing(
            listing(dealer=evidence(counterparty_type="MARKETPLACE_INTERMEDIARY")),
            now=NOW,
        )
        self.assertEqual(result["gates"][2]["status"], "PENDING")

    def test_marketplace_with_documented_protections_can_pass_gate(self):
        dealer = evidence(
            counterparty_type="MARKETPLACE_INTERMEDIARY",
            seller_identity_verified=True,
            authentication_process_documented=True,
            buyer_protection_documented=True,
        )
        result = evaluate_listing(listing(dealer=dealer), now=NOW)
        self.assertEqual(result["gates"][2]["status"], "PASS")

    def test_missing_buyback_is_unknown_not_zero(self):
        result = evaluate_listing(listing(), now=NOW)
        self.assertIsNone(result["economics"]["estimated_immediate_liquidation_gap_usd"])

    def test_stale_buyback_quote_is_not_used(self):
        result = evaluate_listing(
            listing(
                dealer_buyback_per_unit_usd=D("900"),
                dealer_buyback_observed_at=NOW - timedelta(days=3),
            ),
            now=NOW,
        )
        self.assertIsNone(result["economics"]["dealer_buyback_total_usd"])
        self.assertIsNone(result["economics"]["estimated_immediate_liquidation_gap_usd"])

    def test_buyback_requires_own_timestamp(self):
        with self.assertRaises(ValueError):
            listing(dealer_buyback_per_unit_usd=D("900"))


class ComparisonAndPlannerTests(unittest.TestCase):
    def test_divisibility_compares_delivered_cost_per_100g(self):
        a = evaluate_listing(listing(), now=NOW)
        b = evaluate_listing(
            listing(
                sku_title="Four smaller coins",
                fine_troy_oz_per_unit=D("0.0625"),
                quantity=4,
                unit_price_usd=D("237.50"),
            ),
            now=NOW,
        )

        # The comparator is tested with explicit, deterministic tax-provider
        # results. This is test data, not a tax rule embedded in SEEKER.
        for evaluation in (a, b):
            economics = evaluation["economics"]
            pretax = D(economics["pretax_delivered_usd"])
            simulated_tax = (pretax * D("0.05")).quantize(D("0.01"))
            delivered = pretax + simulated_tax
            economics.update({
                "tax_jurisdiction": "TEST-JURISDICTION",
                "tax_classification": "TAXABLE",
                "estimated_tax_rate": "0.05",
                "estimated_tax_usd": format(simulated_tax, "f"),
                "delivered_cost_usd": format(delivered, "f"),
                "delivered_cost_is_complete": True,
            })

        result = compare_divisibility(a, b)
        self.assertEqual(result["metal"], "gold")
        self.assertEqual(result["option_a_delivered_cost_per_100g_usd"], result["option_b_delivered_cost_per_100g_usd"])

    def test_divisibility_rejects_unresolved_delivered_cost(self):
        a = evaluate_listing(listing(), now=NOW)
        b = evaluate_listing(listing(quantity=2), now=NOW)
        with self.assertRaisesRegex(ValueError, "complete delivered cost"):
            compare_divisibility(a, b)

    def test_divisibility_requires_same_metal(self):
        a = evaluate_listing(listing(), now=NOW)
        b = evaluate_listing(
            listing(product_class="silver_coin", metal="silver", spot_price_usd_per_oz=D("45")),
            now=NOW,
        )
        with self.assertRaises(ValueError):
            compare_divisibility(a, b)

    def test_planner_uses_decimal_and_ceiling(self):
        planner = AccumulationPlanner(D("120"), D("80"), months_saved=4)
        result = planner.status_for_target("gold", D("944.57"))
        self.assertEqual(result["available_fund_usd"], "480.00")
        self.assertEqual(result["est_additional_months"], 4)

    def test_zero_monthly_contribution_does_not_divide_by_zero(self):
        planner = AccumulationPlanner(D("0"), D("80"), months_saved=0)
        self.assertIsNone(planner.status_for_target("gold", D("100"))["est_additional_months"])


if __name__ == "__main__":
    unittest.main()
