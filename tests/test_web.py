import json
import os
from pathlib import Path
import tempfile
import unittest
from fastapi.testclient import TestClient

from seeker_engine.web import app, load_profile, save_profile
from seeker_engine.strategy import ContributionSchedule, StrategyProfile


class WebApplicationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "test.sqlite3"
        self.client = TestClient(app)
        self.original_data_dir = os.environ.get("SEEKER_DATA_DIR")
        os.environ["SEEKER_DATA_DIR"] = self.temp_dir.name

    def tearDown(self):
        if self.original_data_dir is None:
            os.environ.pop("SEEKER_DATA_DIR", None)
        else:
            os.environ["SEEKER_DATA_DIR"] = self.original_data_dir
        self.temp_dir.cleanup()

    def test_homepage_serves_first_expedition_interface(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Every great hoard", response.text)
        self.assertIn("Create my initial strategy", response.text)

    def test_health_endpoint_reports_purchasing_disabled(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["purchasing"], "disabled")

    def test_strategy_endpoint_saves_profile_and_builds_plan(self):
        response = self.client.post("/api/strategy", json={
            "amount": "50",
            "currency": "USD",
            "every": 2,
            "unit": "week",
            "goals": ["Build a lasting family reserve"],
            "preferred_categories": ["gold", "silver"],
            "constraints": ["Physical possession", "Reputable sellers"],
            "immediate_objective": "No immediate gift",
        })
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["plan"]["annualized_contribution"], "1300")
        self.assertEqual(body["plan"]["strategy_status"], "READY_FOR_DISCOVERY")
        self.assertIsNone(body["plan"]["category_allocations"])
        self.assertEqual(body["authority"]["purchasing"], "disabled")
        saved = load_profile()
        self.assertEqual(saved["profile"]["contribution"]["amount"], "50")
        self.assertEqual(saved["profile"]["goals"], ["Build a lasting family reserve"])

    def test_one_time_contribution_is_not_annualized(self):
        response = self.client.post("/api/strategy", json={
            "amount": "500", "unit": "once"
        })
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["plan"]["annualized_contribution"])

    def test_invalid_amount_is_rejected(self):
        response = self.client.post("/api/strategy", json={"amount": "-5"})
        self.assertEqual(response.status_code, 422)

    def test_float_precision_is_not_accepted_as_currency_string(self):
        response = self.client.post("/api/strategy", json={"amount": "1.001"})
        self.assertEqual(response.status_code, 422)

    def test_saved_profile_round_trips(self):
        profile = StrategyProfile(
            contribution=ContributionSchedule("50", every=2, unit="week"),
            goals=("Family reserve",),
        )
        save_profile(profile, self.database)
        restored = load_profile(self.database)
        self.assertEqual(restored["profile"]["goals"], ["Family reserve"])
        self.assertEqual(restored["profile"]["contribution"]["amount"], "50")


if __name__ == "__main__":
    unittest.main()
