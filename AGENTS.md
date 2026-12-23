# SiM MARKET LAB repository guidance

## Purpose

This repository contains the public SiM MARKET LAB static website and its stock-report data pipeline.

## Durable rules

- A request to add a company includes researching and creating all three reports (company, valuation, catalysts), updating the report-derived signal, validating, and publishing the completed set. Do not finish at catalogue registration with pending reports. This standing user instruction was confirmed on 2026-11-28.
- Use the supplied v6.2 report rules and the standard site templates. Screenshot or condensed editions are separate deliverables outside the published site unless explicitly requested otherwise.

- Keep the site deployable as a static GitHub Pages project.
- Do not add frameworks or build dependencies unless the user explicitly approves them.
- Keep stock metadata in `data/stocks.json` and dynamic quotes in `data/prices.json`.
- Keep report-derived market signals in `data/signals.json`. Do not calculate them from technical indicators or daily price changes.
- Follow `docs/signal-methodology.md` exactly when creating or updating a signal.
- Do not publish a signal until all three reports are complete and their required evidence passes validation.
- Never place API keys, tokens, passwords, or private data in tracked files.
- Use UTF-8 and preserve Japanese text.
- Every stock must use a stable lowercase `id` and a provider-specific `quoteSymbol`.
- The three report pages are independent. Do not add navigation from one report to another.
- Every report page must contain a direct link to `../../index.html`; do not implement history-based back navigation.
- Reports 2 and 3 may show the shared current quote, but live quotes must not silently recalculate report conclusions or historical valuation assumptions.
- A report button becomes active only when its file exists and its `available` value is `true`.
- If quote retrieval fails, preserve the last valid quote and mark it stale.
- Daily quote updates must never change the report-derived signal.
- Treat all displayed market data as informational and show its timestamp.

## Verification

- After regenerating reports, run `python scripts/rebase_catalyst_impacts.py` so catalyst outcome prices start from the current price (v6.2 rule 05 §6) and carry the separate post-announcement reaction guide, then run `python scripts/apply_report_ui.py` to preserve shared reading controls.
- When new earnings dates are confirmed, add them to `data/report-inputs/earnings-dates-*.json` and run `python scripts/build_event_reactions.py`. Leave unconfirmed dates out instead of estimating them.
- Run `python scripts/validate_site.py`; publishing must stop if it reports an error.
- Parse every changed JSON file.
- Run `python scripts/update_prices.py` when network access is available.
- Test search, market filters, sorting, card/list switching, and mobile layout.
- Check that enabled report links exist and disabled report links cannot be opened.
- The public prediction board (`predictions/index.html`) updates hourly via the "Update prediction board" workflow (`python scripts/build_predictions.py --sheets`, see `docs/prediction-board.md`). For a manual update, export the private sheet as xlsx and run `python scripts/build_predictions.py <export.xlsx>`. Publish only prediction outputs and outcomes; never add reasoning, scores, conditions, option plans, budgets, holdings or sources to `data/predictions.json`.
