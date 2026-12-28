# SEEKER

SEEKER is being developed as a personal acquisition agent for individuals and families building a tangible hard-asset hoard. Its long-term purpose is to help users develop an acquisition strategy, discover and investigate opportunities, evaluate them, and make informed acquisition decisions across precious metals, gemstones, jewelry, fine metalwork, and other physical valuables.

The current runnable capability remains a deterministic precious-metals listing evaluator and manual terminal intake. The product mission and proposed local-first web architecture are documented in [the product foundation](docs/PRODUCT_FOUNDATION.md) and [the architecture plan](docs/ARCHITECTURE.md). The web interface and broad-source discovery integrations are not implemented yet.

## Current implemented capability: manual listing intake

SEEKER now includes a local interactive terminal workflow. It lets you enter one listing and its supporting facts, evaluates the candidate with the existing five-gate engine, and prints an audit-style report. An optional JSON report can be saved to a path you choose.

The workflow is intentionally manual. It does not scrape dealer websites, fetch live spot prices, access checkout, make purchases, or store an owned-asset inventory.

## Requirements and installation

- Python 3.11 or newer.
- No runtime third-party dependencies.

From the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install --editable .
```

If PowerShell blocks virtual-environment activation, run the environment's Python directly:

```powershell
.\.venv\Scripts\python.exe -m pip install --editable .
```

## Run SEEKER

Start the interactive intake:

```powershell
seeker
```

Or, without relying on the installed console command:

```powershell
python -m seeker_engine
```

To save a machine-readable copy of the evaluation:

```powershell
seeker --output reports\candidate-001.json
```

The JSON file contains the evaluation result and entered listing facts represented by the evaluator. It is saved only to the path you specify.

### What you will enter

1. Product identity, product class, metal, fine weight, quantity, price, shipping, payment fee, condition, recognition tier, and inventory status.
2. Product specification and authentication checks.
3. Dealer identity/type, complaint evidence, terms confirmation, payment/shipping notes, and any supporting source reference.
4. Spot price and its observation time, listing/checkout quote and its observation time, optional dealer buyback quote and its observation time.
5. Destination ZIP or ZIP+4 and strategic-scope assessment.

Use the exact facts shown by the listing, dealer, checkout, and source material. A blank optional field remains unknown. Enter zero shipping or payment fees only when the quote confirms zero. Timestamps must include a UTC offset, for example `2026-12-28T10:30:00-06:00`.

### Reading the result

- `WITHIN_BUYING_RULES`: every configured gate passes on the evidence available.
- `PENDING_VERIFICATION`: no gate fails, but one or more facts remain unverified or incomplete.
- `OUTSIDE_BUYING_RULES`: at least one hard gate fails.

The report lists each of the five gates and the reasons for its status. A passing determination means only that a candidate satisfies the configured rules; it does not guarantee future resale value, dealer performance, or suitability for every buyer.

## Important current limitations

- **Tax is unresolved.** SEEKER accepts a destination ZIP and validates its format, but no ZIP-to-jurisdiction or current tax-data provider is configured. It does not assume a tax rate or exemption. Delivered cost and final premium remain incomplete until tax is resolved. The pre-tax premium is a lower bound: if it already exceeds the configured ceiling, the economics gate can fail; if it is below the ceiling, it cannot pass until tax is resolved.
- **No live data.** Spot prices, dealer quotes, shipping, fees, inventory, and buyback quotes are manually entered. SEEKER does not verify those facts on the internet.
- **No inferred checkout terms.** Shipping and payment fees are explicit inputs. The tool does not infer free shipping or surcharges from dealer labels.
- **Buyback is optional but important.** If no current comparable buyback quote is entered, the immediate liquidation gap is reported as unknown, not zero.
- **Evidence quality matters.** A LOW complaint-risk label requires sample size, observation period, and source evidence. Marketplace intermediaries require documented seller identity, authentication process, and buyer protection to pass.
- **No owned-asset records.** SEEKER does not store an owned-asset inventory, home/storage location, account credentials, or KEEPER data. The accumulation planner calculates unspent acquisition funds against a target purchase cost; it does not record what is owned.

## Evaluation engine

The package uses Decimal-first monetary arithmetic; floats and booleans are rejected for money/weight inputs. Listing, spot, and buyback timestamps are independent. Future-dated or stale observations cannot support a verified purchase determination. A good price cannot override a failed integrity or counterparty gate.

Divisibility comparisons require complete delivered cost per 100g of fine metal. They reject unresolved delivered costs rather than silently treating unknown tax as zero.

## Tests

Run the full standard-library test suite:

```powershell
python -m unittest discover -s tests -v
```

The CI matrix tests Python 3.11, 3.12, and 3.13.

## Future work

A ZIP-based jurisdiction/tax provider, manual multi-listing comparison screen, saved candidate library, live dealer ingestion, checkout automation, historical database, and graphical interface are not part of this milestone.
