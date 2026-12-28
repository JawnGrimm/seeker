"""Local-first web application for SEEKER's first expedition."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import sqlite3
import sys
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, field_validator
import uvicorn

from .strategy import ContributionSchedule, StrategyProfile, build_initial_strategy

if getattr(sys, "frozen", False):
    APP_DIR = Path(sys._MEIPASS) / "seeker_engine"
else:
    APP_DIR = Path(__file__).resolve().parent
WEB_DIR = APP_DIR / "web"
DEFAULT_DATA_DIR = Path.home() / ".seeker"


class StrategyRequest(BaseModel):
    amount: str = Field(min_length=1, max_length=32)
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")
    every: int = Field(default=1, ge=1, le=10000)
    unit: Literal["day", "week", "month", "year", "once"] = "week"
    goals: list[str] = Field(default_factory=list, max_length=20)
    preferred_categories: list[str] = Field(default_factory=list, max_length=20)
    excluded_categories: list[str] = Field(default_factory=list, max_length=20)
    constraints: list[str] = Field(default_factory=list, max_length=30)
    existing_collection_context: str = Field(default="", max_length=4000)
    immediate_objective: str = Field(default="", max_length=2000)

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: str) -> str:
        try:
            amount = Decimal(value)
        except InvalidOperation as exc:
            raise ValueError("Enter a valid contribution amount.") from exc
        if not amount.is_finite() or amount <= 0:
            raise ValueError("Contribution amount must be greater than zero.")
        if amount.as_tuple().exponent < -2:
            raise ValueError("Currency contributions may have at most two decimal places.")
        return value


def data_directory() -> Path:
    configured = os.environ.get("SEEKER_DATA_DIR")
    return Path(configured).expanduser() if configured else DEFAULT_DATA_DIR


def database_path() -> Path:
    return data_directory() / "seeker.sqlite3"


def initialize_database(path: Path | None = None) -> None:
    db_path = path or database_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS strategy_profile (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                profile_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )


def save_profile(profile: StrategyProfile, path: Path | None = None) -> None:
    db_path = path or database_path()
    initialize_database(db_path)
    payload = {
        "contribution": {
            "amount": str(profile.contribution.amount),
            "currency": profile.contribution.currency,
            "every": profile.contribution.every,
            "unit": profile.contribution.unit,
        },
        "goals": list(profile.goals),
        "preferred_categories": list(profile.preferred_categories),
        "excluded_categories": list(profile.excluded_categories),
        "constraints": list(profile.constraints),
        "existing_collection_context": profile.existing_collection_context,
        "immediate_objective": profile.immediate_objective,
    }
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """
            INSERT INTO strategy_profile (id, profile_json, updated_at)
            VALUES (1, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                profile_json = excluded.profile_json,
                updated_at = excluded.updated_at
            """,
            (json.dumps(payload), datetime.now(timezone.utc).isoformat()),
        )


def load_profile(path: Path | None = None) -> dict | None:
    db_path = path or database_path()
    if not db_path.exists():
        return None
    with sqlite3.connect(db_path) as connection:
        row = connection.execute(
            "SELECT profile_json, updated_at FROM strategy_profile WHERE id = 1"
        ).fetchone()
    if row is None:
        return None
    return {"profile": json.loads(row[0]), "updated_at": row[1]}


def create_app() -> FastAPI:
    app = FastAPI(
        title="SEEKER",
        description="A local-first personal acquisition agent for tangible hard assets.",
        version="0.2.0",
    )

    @app.get("/", response_class=HTMLResponse)
    def home() -> HTMLResponse:
        page = (WEB_DIR / "index.html").read_text(encoding="utf-8")
        return HTMLResponse(page)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "mode": "local-first", "purchasing": "disabled"}

    @app.get("/api/profile")
    def get_profile() -> dict:
        return load_profile() or {"profile": None, "updated_at": None}

    @app.post("/api/strategy")
    def create_strategy(request: StrategyRequest) -> dict:
        try:
            contribution = ContributionSchedule(
                amount=Decimal(request.amount),
                currency=request.currency,
                every=request.every,
                unit=request.unit,
            )
            profile = StrategyProfile(
                contribution=contribution,
                goals=tuple(request.goals),
                preferred_categories=tuple(request.preferred_categories),
                excluded_categories=tuple(request.excluded_categories),
                constraints=tuple(request.constraints),
                existing_collection_context=request.existing_collection_context,
                immediate_objective=request.immediate_objective,
            )
            plan = build_initial_strategy(profile)
            save_profile(profile)
        except (TypeError, ValueError, InvalidOperation) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        return {
            "profile": {
                "contribution": {
                    "amount": str(contribution.amount),
                    "currency": contribution.currency,
                    "every": contribution.every,
                    "unit": contribution.unit,
                    "description": contribution.description,
                },
                "goals": list(profile.goals),
                "preferred_categories": list(profile.preferred_categories),
                "excluded_categories": list(profile.excluded_categories),
                "constraints": list(profile.constraints),
                "existing_collection_context": profile.existing_collection_context,
                "immediate_objective": profile.immediate_objective,
            },
            "plan": {
                "annualized_contribution": (
                    str(plan.annualized_contribution)
                    if plan.annualized_contribution is not None else None
                ),
                "monthly_equivalent": (
                    str(plan.monthly_equivalent)
                    if plan.monthly_equivalent is not None else None
                ),
                "allocation_policy": plan.allocation_policy,
                "category_allocations": plan.category_allocations,
                "strategy_status": plan.strategy_status,
                "next_actions": list(plan.next_actions),
                "operating_notes": list(plan.operating_notes),
            },
            "authority": {
                "research": "not_connected",
                "recommendations": "not_implemented",
                "purchasing": "disabled",
            },
        }

    return app


app = create_app()


def main() -> None:
    """Start the local-only web server."""
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=int(os.environ.get("SEEKER_PORT", "8765")),
        reload=False,
    )


if __name__ == "__main__":
    main()
