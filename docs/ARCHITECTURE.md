# SEEKER architecture

## Architectural direction

Build a local-first web application with replaceable external-service adapters. The browser is the primary interface; a Python backend owns validation, strategy calculations, evaluation, persistence, and orchestration.

The existing deterministic precious-metals evaluation engine remains the source of truth for the product classes it supports. Web forms, conversational interfaces, and future AI providers must call domain services rather than reimplement acquisition calculations.

## Proposed stack

- **Frontend:** React + TypeScript.
- **Backend:** Python + FastAPI.
- **Domain models:** Python dataclasses and strict validation; Decimal for monetary arithmetic.
- **Persistence:** SQLite for the initial local-first release, behind repository interfaces so a later database can replace it.
- **Testing:** pytest or the repository's existing unittest convention during the transition; domain logic must remain testable without network access.
- **External services:** explicit adapters for market data, dealer/catalog discovery, local business discovery, auctions/marketplaces, and optional language-model providers.

The web stack will introduce dependencies only when the first runnable web milestone is implemented. The deterministic domain package should remain independently importable and testable.

## Logical components

### 1. Web client

Conversation, onboarding, contribution schedule, strategy overview, opportunity comparisons, evidence detail, and decision history. It presents facts and agent explanations but does not calculate authoritative acquisition economics.

### 2. Agent orchestration

Turns user intent into structured tasks, calls strategy/discovery/evaluation services, asks follow-up questions when necessary, and explains results. It is not the authority for arithmetic, evidence status, or permissions.

### 3. Strategy domain

Represents contribution capacity, recurrence, objectives, preferences, constraints, and the adaptive acquisition plan. It should not hard-code a universal allocation. Category priorities are derived from user context and revised as context or opportunities change.

### 4. Discovery adapters

Each source type has its own adapter: online dealers, marketplaces, local businesses, auctions, and other sources. Adapters return normalized candidate records with source identity, source URL, observation time, and the exact facts supplied by the source. An adapter must not invent missing values.

### 5. Evaluation domain

Evaluates a candidate using product-specific rules. Shared dimensions may include authenticity, material composition, acquisition cost, counterparty reliability, market evidence, liquidity, condition, and strategic fit. Category-specific evaluators are required for bullion, gemstones, jewelry, and crafted goods.

The existing five-gate bullion evaluator is retained; it is not assumed to be a complete evaluator for every future category.

### 6. Evidence and persistence

Store observations with provenance, timestamps, evidence type, and verification state. Preserve the distinction between an advertised price, observed listing price, checkout-confirmed price, independent appraisal, and executable buyback quote.

### 7. Authority and safety boundary

The initial application is research-and-recommendation only. Future purchasing must use a separate authorization service with user-defined budgets, per-transaction limits, approved categories, seller/source restrictions, confirmation requirements, and an auditable transaction log. The agent cannot grant or expand its own authority.

## Data flow

1. User describes goals, contribution capacity, preferences, and constraints.
2. Strategy service builds or updates an explainable plan.
3. Agent creates discovery tasks from the plan and any immediate acquisition objective.
4. Source adapters return normalized opportunities and provenance.
5. Product-specific evaluators assess each candidate.
6. Agent presents recommendations, risks, unknowns, and the option to wait.
7. User decisions and observed outcomes inform future strategy revisions.

## First implementation sequence

1. Add a tested contribution-schedule and strategy foundation without hard-coded category percentages.
2. Add a runnable local web shell and API that call the domain services.
3. Add structured acquisition objectives and conversation state.
4. Add discovery adapter contracts and one real source integration at a time.
5. Add normalized opportunity records and category-specific evaluation.
6. Add persistence and recurring monitoring.
7. Consider bounded purchasing only after the preceding stages have demonstrated reliability.

## Non-goals

- No dependency on a specific AI provider.
- No hard-coded home location, tax jurisdiction, or dealer.
- No treating search snippets as verified checkout facts.
- No forced purchase cadence or allocation quotas.
- No purchase execution in the proof of concept.
