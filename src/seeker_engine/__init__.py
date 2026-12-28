"""SEEKER's deterministic physical-bullion acquisition evaluation engine."""

from .compare import compare_divisibility
from .evaluator import classify_evidence_status, evaluate_listing
from .models import (
    AcquisitionRules,
    DealerEvidence,
    EvidenceReference,
    GateResult,
    ListingCandidate,
    TROY_OZ_TO_G,
    to_decimal,
)
from .planner import AccumulationPlanner
from .tax import TaxRuleResult, evaluate_sales_tax
from .strategy import ContributionSchedule, StrategyPlan, StrategyProfile, build_initial_strategy

__all__ = [
    "AcquisitionRules",
    "AccumulationPlanner",
    "ContributionSchedule",
    "DealerEvidence",
    "EvidenceReference",
    "GateResult",
    "ListingCandidate",
    "StrategyPlan",
    "StrategyProfile",
    "TROY_OZ_TO_G",
    "TaxRuleResult",
    "build_initial_strategy",
    "classify_evidence_status",
    "compare_divisibility",
    "evaluate_listing",
    "evaluate_sales_tax",
    "to_decimal",
]
