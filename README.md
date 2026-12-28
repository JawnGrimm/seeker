# SEEKER

SEEKER is a personal acquisition agent for individuals and families building a tangible hard-asset hoard. Its long-term purpose is to help users develop an acquisition strategy, discover and investigate opportunities, evaluate them, and make informed acquisition decisions across precious metals, gemstones, jewelry, fine metalwork, and other physical valuables.

The current first web milestone provides local browser-based onboarding, contribution-schedule planning, and persistent strategy-profile storage. The existing deterministic precious-metals evaluator and manual terminal intake remain available. Product direction and architecture are documented in [the product foundation](docs/PRODUCT_FOUNDATION.md) and [the architecture plan](docs/ARCHITECTURE.md).

## First Expedition web application

### Run the standalone Windows app (no Python installation)

The Windows build is a single executable. Download the **SEEKER-Windows-x64** artifact from the latest successful **SEEKER CI and Windows build** workflow run, then double-click `SEEKER.exe`. SEEKER starts its local service and opens the dashboard in your default browser.

Keep the SEEKER console window open while using the app; closing it stops the local service. The server binds to `127.0.0.1` only. Your saved profile remains in `%USERPROFILE%\\.seeker\\seeker.sqlite3` between runs. No Python, PowerShell commands, PATH changes, or virtual-environment activation are required.

### Build from source (developer path)

Python 3.11 or newer is required. From the repository root:

```powershell
py -3.11 -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
python -m pip install --editable ".[test]"
seeker-web
```

Then open http://127.0.0.1:8765. The server is local-only and is not exposed to the local network.

The SQLite database is stored in `%USERPROFILE%\\.seeker\\seeker.sqlite3` on Windows (or `~/.seeker/seeker.sqlite3` on other platforms). Set `SEEKER_DATA_DIR` to choose a different local data directory. Set `SEEKER_PORT` to change the port.

### What works in this milestone

- Enter any positive contribution amount and recurrence interval (days, weeks, months, years, or one-time).
- Describe long-term goals, preferred acquisition categories, practical constraints, existing collection context, and an immediate objective such as a gift.
- Generate an initial strategy brief using the existing Decimal-based strategy domain.
- See annualized and monthly-equivalent contribution capacity when applicable.
- Preserve the profile locally in SQLite and restore it on the next visit.
- Keep category allocations open until the user's goals and constraints provide enough context.

### Important limitations

This is the first web application milestone, not the completed autonomous acquisition agent. The interface does not yet provide an AI-powered conversation, live online/local sourcing, market data, recommendations, gemstone appraisal, inventory management, or purchase execution. It does not fabricate listings or market prices. Research is not connected and purchasing is disabled.

The first conversational interface is a structured onboarding experience with free-text objectives. A later milestone will add a genuine conversation/orchestration layer and discovery adapters.

## Existing manual precious-metals evaluator

The terminal workflow remains available to developers:

```powershell
seeker
```

It evaluates one manually entered listing against the existing five-gate engine and can save an optional JSON report. It does not scrape dealer websites, fetch live spot prices, access checkout, make purchases, or store an owned-asset inventory.

The engine uses Decimal-first monetary arithmetic. Unknown tax, incomplete delivered cost, stale evidence, and unverified seller/product facts remain explicit rather than being silently assumed.

## Tests

Run the full suite:

```powershell
python -m unittest discover -s tests -v
```

GitHub Actions tests Python 3.11, 3.12, and 3.13, then builds and smoke-tests the standalone Windows executable.
