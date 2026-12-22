"""Shared helpers for the 2026-12-22 refresh of every published stock.

The refresh keeps each report family's own generator or renderer. These helpers
only do the parts that are the same everywhere:

* fixed base prices for the refresh (US: 2026-12-21 close, JP: 2026-12-22 close),
* undoing the catalyst rebase of a bundle so that a renderer can redraw it and
  scripts/rebase_catalyst_impacts.py can convert it again from the new price,
* recomputing the scenario metrics and priced-in values for a new price,
* the report-derived signal (docs/signal-methodology.md) and stocks.json fields.

Run scripts/refresh_20261222.py, then rebase_catalyst_impacts.py and
apply_report_ui.py. No network access.
"""
from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MATERIALS = ROOT.parent / "report-generation-materials"
DATE = "2026-12-22"
MARK = "今の株価起点のイベント後株価（05 §6）"
INPUT_MARK = "条件付き価値の計算入力："

# Last completed regular-session close before the refresh (Yahoo Finance daily bars).
US_ASOF = "2026-12-21T21:00:00+00:00"
JP_ASOF = "2026-12-22T06:30:00+00:00"
CLOSES = {
    "planet-labs-pl": (14.14, US_ASOF),
    "rocket-lab-rklb": (61.12, US_ASOF),
    "redwire-rdw": (6.82, US_ASOF),
    "gorilla-technology-grrr": (5.92, US_ASOF),
    "abcellera-abcl": (11.45, US_ASOF),
    "asp-isotopes-aspi": (3.24, US_ASOF),
    "moonlake-mltx": (14.44, US_ASOF),
    "credo-crdo": (100.83, US_ASOF),
    "zeta-global-zeta": (38.80, US_ASOF),
    "sealsq-laes": (2.95, US_ASOF),
    "eli-lilly-lly": (1314.47, US_ASOF),
    "coreweave-crwv": (54.86, US_ASOF),
    "spacex-spcx": (151.77, US_ASOF),
    "tesla-tsla": (391.54, US_ASOF),
    "anthropic-ant": (148.50, US_ASOF),
    "ast-spacemobile-asts": (32.83, US_ASOF),
    "kioxia-285a": (9150.0, JP_ASOF),
    "paycloud-4015": (320.0, JP_ASOF),
    "sumitomo-electric-5802": (1541.5, JP_ASOF),
    "furukawa-electric-5801": (2083.5, JP_ASOF),
    "murata-6981": (5476.0, JP_ASOF),
}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_calc():
    spec = importlib.util.spec_from_file_location("calc_reference", MATERIALS / "10_calculation_reference.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bundle_path(stock_id: str) -> Path:
    return ROOT / "data/reports" / f"{stock_id}.json"


def load_bundle(stock_id: str) -> dict:
    return json.loads(bundle_path(stock_id).read_text(encoding="utf-8"))


def save_bundle(stock_id: str, bundle: dict) -> None:
    bundle_path(stock_id).write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def unconvert(bundle: dict) -> None:
    """Restore the model-value outcomes that rebase_catalyst_impacts.py replaced.

    The rebase added (X − base) × future / current to the old price. The inverse
    uses the old price stored in the bundle, so it must run before meta.price changes.
    """
    meta, cases, cap = bundle["meta"], bundle["scenario"]["cases"], bundle["capital_structure"]
    p0, base, future, current = meta["price"], cases[1]["price"], cases[1]["diluted_shares"], cap["diluted_shares"]
    for catalyst in bundle["catalyst_report"]["catalysts"]:
        for outcome in catalyst["outcomes"]:
            note = outcome.get("method_note", "")
            if not outcome.get("quantifiable") or not note.startswith(MARK):
                continue
            values = sorted(base + (v - p0) * current / future for v in outcome["price_range"])
            outcome["price_range"] = values
            outcome["price_change_pct_range"] = [(v / p0 - 1) * 100 for v in values]
            outcome["method_note"] = note.split(INPUT_MARK, 1)[1] if INPUT_MARK in note else note


def reprice(bundle: dict, stock_id: str, valuation_date: str = DATE) -> float:
    """Move a bundle to the refresh price and recompute every price-derived field."""
    calc = load_calc()
    price, price_as_of = CLOSES[stock_id]
    meta, cap, scenario = bundle["meta"], bundle["capital_structure"], bundle["scenario"]
    stamp = now()
    meta.update(price=price, price_as_of=price_as_of, valuation_date=valuation_date, source_cutoff=stamp, generated_at=stamp)
    cap["market_cap"] = calc.market_cap(price, cap["diluted_shares"])
    recompute_scenario(bundle, calc)
    for catalyst in bundle["catalyst_report"]["catalysts"]:
        for outcome in catalyst["outcomes"]:
            if outcome.get("quantifiable"):
                outcome["price_change_pct_range"] = [calc.pct_change(v, price) for v in outcome["price_range"]]
    recompute_priced_in(bundle, calc)
    for source in bundle["sources"]:
        source["accessed_at"] = stamp
    bundle.setdefault("validation_summary", {})["generated_at"] = stamp
    return price


def recompute_scenario(bundle: dict, calc=None) -> None:
    calc = calc or load_calc()
    price = bundle["meta"]["price"]
    scenario = bundle["scenario"]
    xs = [c["price"] for c in scenario["cases"]]
    probs = [c["probability"] for c in scenario["cases"]]
    expected = calc.expected_price(xs, probs)
    raw, display = calc.band_position(price, xs[0], xs[2])
    scenario["computed"].update(
        expected_price=expected,
        expected_delta_pct=calc.pct_change(expected, price),
        raw_band_position_pct=raw,
        display_band_position_pct=display,
        endpoint_rr=calc.endpoint_rr(price, xs[0], xs[2]),
        market_score=calc.market_score(price, xs[0], xs[2]),
        own_score=calc.own_score(expected, xs[0], xs[2]),
        supplemental_score=calc.supplemental_score(price, expected, xs[0], probs[0]),
    )


def recompute_priced_in(bundle: dict, calc=None) -> None:
    calc = calc or load_calc()
    report = bundle["catalyst_report"]
    equity = calc.market_cap(bundle["meta"]["price"], bundle["capital_structure"]["diluted_shares"])
    for catalyst in report["catalysts"]:
        priced = catalyst["priced_in"]
        if priced.get("quantifiable") and priced.get("method") == "EQUITY_VALUE":
            raw = calc.priced_in_pct(equity, priced["event_excluded_equity_value"], priced["full_success_incremental_equity_value"])
            priced["raw_implied_pct"] = raw
            priced["percent_range"] = [max(0.0, min(100.0, raw - 10)), max(0.0, min(100.0, raw + 10))]
    overall = report.get("overall_priced_in", {})
    if overall.get("quantifiable"):
        groups = {g["id"]: g for g in report["dependency_groups"]}
        inc = sum(groups[g]["full_success_incremental_equity_value"] for g in overall["included_group_ids"])
        raw = calc.priced_in_pct(equity, overall["all_events_excluded_equity_value"], inc)
        overall["raw_implied_pct"] = raw
        overall["percent_range"] = [max(0.0, min(100.0, raw - 10)), max(0.0, min(100.0, raw + 10))]


def set_claim(bundle: dict, claim_id: str, statement: str, classification: str = "CONFIRMED",
              source_ids: list[str] | None = None, confidence: str = "MEDIUM", calculation_id=None) -> None:
    """Add or replace one claim and keep the sources' back-references in step."""
    claims = bundle["claims"]
    item = next((c for c in claims if c["id"] == claim_id), None)
    if item is None:
        item = {"id": claim_id}
        claims.append(item)
    if classification == "MODEL_ESTIMATE" and not calculation_id:
        calculation_id = item.get("calculation_id") or "model_assumption_20261222"
    item.update(statement=statement, classification=classification, as_of=bundle["meta"]["valuation_date"],
                source_ids=source_ids or item.get("source_ids") or [bundle["sources"][0]["id"]],
                calculation_id=calculation_id, confidence=confidence)
    sync_sources(bundle)


def add_source(bundle: dict, source_id: str, title: str, url: str, published: str | None, publisher: str,
               source_type: str = "NEWS", primary: bool = False) -> None:
    sources = [s for s in bundle["sources"] if s["id"] != source_id]
    sources.append(dict(id=source_id, title=title, publisher=publisher, url=url, published_at=published,
                        accessed_at=now(), source_type=source_type, is_primary=primary, supports_claim_ids=[]))
    bundle["sources"] = sources
    sync_sources(bundle)


def sync_sources(bundle: dict) -> None:
    for source in bundle["sources"]:
        source["supports_claim_ids"] = [c["id"] for c in bundle["claims"] if source["id"] in c.get("source_ids", [])]


def replace_text(bundle: dict, pairs: list[tuple[str, str]]) -> None:
    """Replace stale wording (old base price, old dates) anywhere in the bundle."""
    text = json.dumps(bundle, ensure_ascii=False)
    for old, new in pairs:
        old_json, new_json = json.dumps(old, ensure_ascii=False)[1:-1], json.dumps(new, ensure_ascii=False)[1:-1]
        if old_json not in text:
            raise ValueError(f"text not found: {old[:60]}")
        text = text.replace(old_json, new_json)
    bundle.clear()
    bundle.update(json.loads(text))


def valuation_score(price: float, bear: float, base: float, bull: float) -> float:
    """Signal methodology §1: Bear→Base maps to 0–50, Base→Bull to 50–100."""
    if price <= base:
        score = 50 * (price - bear) / (base - bear)
    else:
        score = 50 + 50 * (price - base) / (bull - base)
    return round(min(100.0, max(0.0, score)), 1)


def make_signal(stock_id: str, bundle: dict, catalysts: float, business_risk: float, summary: str,
                revision: str | None = None) -> dict:
    cases = bundle["scenario"]["cases"]
    price = bundle["meta"]["price"]
    valuation = valuation_score(price, *[c["price"] for c in cases])
    position = round(valuation * 0.6 + catalysts * 0.25 + business_risk * 0.15, 1)
    zone = "売られすぎ" if position <= 30 else "買われすぎ" if position >= 70 else "中立"
    return dict(position=position, zone=zone, asOf=bundle["meta"]["valuation_date"],
                components=dict(valuation=valuation, catalysts=catalysts, businessRisk=business_risk),
                reportRevision=revision or f"{stock_id}-{bundle['meta']['valuation_date']}-v1", summary=summary)


def publish_signal(stock_id: str, signal: dict) -> None:
    path = ROOT / "data/signals.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["signals"][stock_id] = signal
    data["updatedAt"] = now()
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    path = ROOT / "data/stocks.json"
    stocks = json.loads(path.read_text(encoding="utf-8"))
    for stock in stocks["stocks"]:
        if stock["id"] == stock_id:
            stock["reportAsOf"] = signal["asOf"]
            stock["reportRevision"] = signal["reportRevision"]
    path.write_text(json.dumps(stocks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
