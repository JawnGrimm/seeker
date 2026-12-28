# SEEKER

SEEKER is a deterministic acquisition-evaluation engine for people buying and personally possessing physical precious metals.

It evaluates a candidate listing against explicit product-integrity, acquisition-economics, counterparty, liquidity/recognition, and strategic-scope rules. It is not a brokerage, trading system, portfolio tracker, dealer marketplace, or substitute for tax/legal advice.

## Foundation Hardening

This milestone provides:
- A Python package with separated models, tax classification, evaluation, divisibility comparison, and accumulation planning.
- Decimal-first monetary arithmetic; floats and booleans are rejected for money/weight fields.
- Explicit validation for quantities, product/metal combinations, timestamps, and evidence.
- Independent listing, spot, and buyback quote timestamps.
- Conservative determinations: WITHIN_BUYING_RULES, PENDING_VERIFICATION, or OUTSIDE_BUYING_RULES.
- A five-gate audit trail; no good price can override a failed integrity or counterparty gate.
- Unit tests using Python's standard library.

Live dealer ingestion, checkout automation, a historical database, a web UI, alerts, and production ZIP-based jurisdiction and tax-rate resolution are intentionally outside this milestone.

## Requirements and local use

Python 3.11 or newer; no runtime third-party dependencies.

\`\`\`bash
python -m pip install --editable .
python -m unittest discover -s tests -v
\`\`\`

Money-like inputs must be Decimal, string, or integer. Floats are rejected to avoid binary floating-point drift.

## Evaluation semantics

- WITHIN_BUYING_RULES: every configured gate passes on the evidence available.
- PENDING_VERIFICATION: no gate fails, but one or more facts remain unverified or incomplete.
- OUTSIDE_BUYING_RULES: at least one hard gate fails.

A passing determination means only that a candidate satisfies the configured rules. It does not guarantee future resale value, dealer performance, or suitability for every buyer.

Shipping and payment fees are explicit quote inputs in this milestone. The engine does not infer free shipping or payment surcharges from dealer labels; the checkout calculator is a later milestone.

The premium ceiling check uses the pre-tax acquisition premium as a conservative lower bound when destination tax is unresolved. If that lower bound already exceeds the configured ceiling, the economics gate can conclusively FAIL: tax can increase the acquisition cost, not reduce it. If the pre-tax premium is within the ceiling, the gate remains PENDING until tax is resolved; it cannot PASS on a pre-tax figure alone. The evaluation reports both `pre_tax_acquisition_premium_pct` and (only when available) `acquisition_premium_pct` for the final delivered-cost premium.

Divisibility comparisons are specifically comparisons of complete delivered cost per 100g of fine metal. They reject evaluations with unresolved delivered cost rather than silently treating unknown tax as zero. Tests of the comparator use explicit simulated tax-provider results; those fixtures are not jurisdictional rules and do not add location-specific assumptions to the engine.

## Tax handling

The engine accepts a destination ZIP code (as a string, preserving leading zeros) and validates ZIP / ZIP+4 syntax. It contains no state-, city-, county-, or ZIP-specific tax rules. Until a ZIP-based jurisdiction resolver and current product-specific tax-data provider are configured, tax treatment remains REVIEW_REQUIRED and the engine withholds a complete delivered cost. This is intentional: SEEKER must never infer a tax rate or exemption from a hardcoded home location.

## Evidence and counterparty handling

Listing, spot and buyback timestamps are independent. Future-dated or stale observations cannot support a verified purchase determination. A missing buyback quote means the immediate liquidation gap is unknown, not zero.

A marketplace intermediary remains pending until seller identity, authentication process and buyer protection are documented. A LOW complaint-risk label requires sample size, observation period, and source evidence.

## Privacy boundary

This package does not store an owned-asset inventory, home/storage location, account credentials, or KEEPER data. The accumulation planner calculates unspent acquisition funds against a target purchase cost; it does not record what is owned.
