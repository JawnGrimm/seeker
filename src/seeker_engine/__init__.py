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

__all__ = [
    "AcquisitionRules",
    "AccumulationPlanner",
    "DealerEvidence",
    "EvidenceReference",
    "GateResult",
    "ListingCandidate",
    "TROY_OZ_TO_G",
    "TaxRuleResult",
    "classify_evidence_status",
    "compare_divisibility",
    "evaluate_listing",
    "evaluate_sales_tax",
    "to_decimal",
]
