import unittest
from decimal import Decimal

from seeker_engine.cli import parse_timestamp, render_report


class TimestampInputTests(unittest.TestCase):
    def test_timestamp_with_offset_is_accepted(self):
        parsed = parse_timestamp("2026-12-28T10:30:00-06:00")
        self.assertEqual(parsed.utcoffset().total_seconds(), -21600)

    def test_naive_timestamp_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "UTC offset"):
            parse_timestamp("2026-12-28T10:30:00")


class ReportTests(unittest.TestCase):
    def test_report_exposes_unresolved_tax_and_pending_gate(self):
        evaluation = {
            "sku_title": "Example 1 oz gold coin",
            "dealer": "Example Dealer",
            "final_determination": "PENDING_VERIFICATION",
            "evidence_status": "VERIFIED",
            "evidence_notes": [],
            "economics": {
                "total_fine_oz": "1", "total_fine_g": "31.1034768",
                "fine_spot_value_usd": "3600", "merchandise_subtotal_usd": "3800",
                "shipping_usd": "0", "payment_fee_usd": "0",
                "pretax_delivered_usd": "3800", "destination_zip": "00501",
                "tax_classification": "REVIEW_REQUIRED", "tax_jurisdiction": None,
                "delivered_cost_usd": None, "pre_tax_acquisition_premium_pct": "5.55",
                "acquisition_premium_pct": None, "dealer_buyback_total_usd": None,
                "estimated_immediate_liquidation_gap_pct": None,
            },
            "gates": [{
                "gate": "2. Acquisition Economics", "status": "PENDING",
                "reasons": ["Destination tax remains unresolved."],
            }],
        }
        report = render_report(evaluation)
        self.assertIn("PENDING_VERIFICATION", report)
        self.assertIn("00501", report)
        self.assertIn("INCOMPLETE — tax unresolved", report)
        self.assertIn("[PENDING] 2. Acquisition Economics", report)
        self.assertIn("Unknown", report)


if __name__ == "__main__":
    unittest.main()
