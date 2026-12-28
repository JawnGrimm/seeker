import unittest
from decimal import Decimal

from seeker_engine.strategy import (
    ContributionSchedule,
    StrategyProfile,
    build_initial_strategy,
)


class ContributionScheduleTests(unittest.TestCase):
    def test_fifty_dollars_every_two_weeks_annualizes_to_1300(self):
        schedule = ContributionSchedule(
            amount=Decimal("50"), currency="USD", every=2, unit="week"
        )
        self.assertEqual(schedule.annualized_amount, Decimal("1300"))
        self.assertEqual(schedule.monthly_equivalent, Decimal("1300") / Decimal("12"))

    def test_monthly_and_custom_day_intervals_are_supported(self):
        monthly = ContributionSchedule(Decimal("125"), every=1, unit="month")
        fortnight = ContributionSchedule(Decimal("50"), every=14, unit="day")
        self.assertEqual(monthly.annualized_amount, Decimal("1500"))
        self.assertGreater(fortnight.annualized_amount, Decimal("1300"))

    def test_one_time_contribution_has_no_recurring_annualized_value(self):
        schedule = ContributionSchedule(Decimal("500"), unit="once")
        self.assertIsNone(schedule.annualized_amount)
        self.assertIsNone(schedule.monthly_equivalent)

    def test_float_amount_is_rejected(self):
        with self.assertRaises(TypeError):
            ContributionSchedule(50.0)  # type: ignore[arg-type]

    def test_invalid_currency_is_rejected(self):
        with self.assertRaises(ValueError):
            ContributionSchedule(Decimal("50"), currency="usd")


class InitialStrategyTests(unittest.TestCase):
    def test_strategy_does_not_invent_category_percentages(self):
        profile = StrategyProfile(
            contribution=ContributionSchedule(Decimal("50"), every=2, unit="week"),
            goals=("Build a lasting family reserve",),
            preferred_categories=("gold", "silver"),
            constraints=("Physical possession",),
        )
        plan = build_initial_strategy(profile)
        self.assertEqual(plan.strategy_status, "READY_FOR_DISCOVERY")
        self.assertEqual(plan.allocation_policy, "ADAPTIVE_FROM_USER_GOALS")
        self.assertIsNone(plan.category_allocations)
        self.assertIn("Contribution capacity is not a spending quota; unspent funds may be held for a better opportunity.", plan.operating_notes)

    def test_incomplete_context_requests_conversation(self):
        profile = StrategyProfile(
            contribution=ContributionSchedule(Decimal("25"), every=1, unit="week")
        )
        plan = build_initial_strategy(profile)
        self.assertEqual(plan.strategy_status, "NEEDS_CONVERSATION")
        self.assertTrue(any("Ask what the user wants" in action for action in plan.next_actions))

    def test_immediate_objective_is_preserved_as_separate_context(self):
        profile = StrategyProfile(
            contribution=ContributionSchedule(Decimal("100"), every=1, unit="month"),
            immediate_objective="Find a meaningful anniversary gift",
        )
        plan = build_initial_strategy(profile)
        self.assertTrue(any("immediate objective" in action for action in plan.next_actions))


if __name__ == "__main__":
    unittest.main()
