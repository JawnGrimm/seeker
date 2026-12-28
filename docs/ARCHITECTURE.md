# SEEKER architecture

## Architectural direction

SEEKER is a local-first web application. The browser is the primary interface; a Python backend owns validation, strategy calculations, evaluation, persistence, and orchestration. The backend binds to loopback by default and stores user strategy data in a local SQLite database.

The existing deterministic precious-metals evaluation engine remains the source of truth for the product classes it supports. Web forms, conversational interfaces, and future AI providers must call domain services rather than reimplement acquisition calculations.

## Implemented first web slice

- **Web server:** FastAPI + Uvicorn.
- **Initial interface:** responsive server-served HTML/CSS/JavaScript, deliberately dependency-light while the workflow is being proven.
- **Domain models:** Python dataclasses and strict validation; Decimal for monetary arithmetic.
- **Persistence:** SQLite in the user's local SEEKER data directory.
- **Tests:** unittest plus FastAPI TestClient.
- **Security posture:** loopback-only server by default; no purchasing endpoints or credentials.

A React + TypeScript client remains a reasonable later evolution if the interface complexity warrants a separate frontend build. The initial web slice avoids introducing a Node toolchain before there is a demonstrated need.

## Logical components

### 1. Web client

The first slice provides the Steward landing experience, contribution schedule, goals, preferred categories, constraints, existing-collection context, immediate objective, and an initial strategy brief. It presents facts and agent explanations but does not calculate authoritative acquisition economics.

### 2. Agent orchestration

The initial slice does not claim to provide a generative conversational agent. The current form captures structured and free-text user context. A later orchestration service will turn user intent into structured tasks, call strategy/discovery/evaluation services, ask follow-up questions, and explain results. It is not the authority for arithmetic, evidence status, or permissions.

### 3. Strategy domain

Represents contribution capacity, recurrence, objectives, preferences, constraints, and the adaptive acquisition plan. It does not hard-code a universal allocation. Category priorities are derived from user context and revised as context or opportunities change. Contribution capacity is not a spending quota.

### 4. Discovery adapters

Planned source adapters include online dealers, marketplaces, local businesses, auctions, and other sources. Adapters will return normalized candidate records with source identity, source URL, observation time, and the exact facts supplied by the source. An adapter must not invent missing values. No live discovery adapter is implemented in the first web slice.

### 5. Evaluation domain

Evaluates a candidate using product-specific rules. Shared dimensions may include authenticity, material composition, acquisition cost, counterparty reliability, market evidence, liquidity, condition, and strategic fit. Category-specific evaluators are required for bullion, gemstones, jewelry, and crafted goods.

The existing five-gate bullion evaluator is retained; it is not assumed to be a complete evaluator for every future category.

### 6. Evidence and persistence

The first web slice persists the strategy profile. Future opportunity observations must retain provenance, timestamps, evidence type, and verification state. Preserve the distinction between an advertised price, observed listing price, checkout-confirmed price, independent appraisal, and executable buyback quote.

### 7. Authority and safety boundary

The initial application is research-and-recommendation only. The first web slice has no purchase capability. Future purchasing must use a separate authorization service with user-defined budgets, per-transaction limits, approved categories, seller/source restrictions, confirmation requirements, and an auditable transaction log. The agent cannot grant or expand its own authority.

## Data flow

1. User describes goals, contribution capacity, preferences, and constraints.
2. Strategy service builds an explainable initial plan.
3. A future agent creates discovery tasks from the plan and any immediate acquisition objective.
4. Future source adapters return normalized opportunities and provenance.
5. Product-specific evaluators assess each candidate.
6. The agent presents recommendations, risks, unknowns, and the option to wait.
7. User decisions and observed outcomes inform future strategy revisions.

## Next implementation sequence

1. Add the web application and local persistence for strategy profiles.
2. Add structured acquisition objectives and a genuine conversation/orchestration layer.
3. Add discovery adapter contracts and one real online/local source integration at a time.
4. Add normalized opportunity records and category-specific evaluation.
5. Add continuous monitoring, contribution tracking, and strategy revisions.
6. Add collection stewardship.
7. Consider bounded purchasing only after the preceding stages have demonstrated reliability.

## Non-goals

- No dependency on a specific AI provider.
- No hard-coded home location, tax jurisdiction, or dealer.
- No treating search snippets as verified checkout facts.
- No forced purchase cadence or allocation quotas.
- No purchase execution in the proof of concept.
