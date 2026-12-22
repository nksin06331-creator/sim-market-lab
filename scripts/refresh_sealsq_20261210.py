"""Rebuild SEALSQ's three reports for the 2026-12-10 news refresh.

New inputs: docs/reports/sealsq-refresh-inputs-20261210.json (Texas Instruments
agreements, QuintessenceLabs LOI terms, Euronext Growth Paris trading start).
Reuses the 2026-11-27 specialty builder with the new analysis date, fetches the
latest Yahoo Finance daily quote, then updates stocks.json, signals.json and the
LAES quote. Run scripts/rebase_catalyst_impacts.py and apply_report_ui.py after it.
"""
from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

import refresh_specialty_reports_20261127 as builder

ROOT = Path(__file__).resolve().parents[1]
DATE = "2026-12-10"
QUOTE = "https://query1.finance.yahoo.com/v8/finance/chart/LAES?range=3mo&interval=1d"
OLD_LAES_NOTE = " 現在時価総額が、標準の将来現金等を固定した失敗側価値より低く、市場は当方より大きな資金流出・投資損失・希薄化等を見込む可能性があります。"


def valuation_score(price: float, bear: float, base: float, bull: float) -> float:
    """Signal methodology §1: Bear→Base maps to 0–50, Base→Bull to 50–100."""
    if price <= base:
        score = 50 * (price - bear) / (base - bear)
    else:
        score = 50 + 50 * (price - base) / (bull - base)
    return round(min(100.0, max(0.0, score)), 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--materials", type=Path, default=ROOT.parent / "report-generation-materials")
    args = parser.parse_args()
    profile = json.loads((ROOT / "docs/reports/sealsq-refresh-inputs-20261210.json").read_text(encoding="utf-8"))
    request = urllib.request.Request(QUOTE, headers={"User-Agent": "Mozilla/5.0 (compatible; SiMMarketLab/1.0)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        profile["quote"] = json.load(response)["chart"]["result"][0]
    price = profile["quote"]["meta"]["regularMarketPrice"]
    cases = []
    for item in profile["inputs"]:
        cases.append((item["ev"] + item["cash"] - profile["debt"] - profile["nci"]) / item["shares"])
    profile["components"]["valuation"] = valuation_score(price, *cases)

    builder.DATE = DATE
    result = builder.build(profile, args.materials)

    bundle_path = ROOT / "data/reports/sealsq-laes.json"
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    note = bundle["catalyst_report"]["overall_priced_in"]["method_note"]
    if price * profile["N"] > bundle["catalyst_report"]["overall_priced_in"].get("event_excluded_equity_value", 0) and OLD_LAES_NOTE in note:
        bundle["catalyst_report"]["overall_priced_in"]["method_note"] = note.replace(OLD_LAES_NOTE, "")
        bundle_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for page in (ROOT / "stocks/sealsq-laes").glob("*.html"):
            text = page.read_text(encoding="utf-8")
            page.write_text(text.replace(OLD_LAES_NOTE.strip(), ""), encoding="utf-8")

    signals_path = ROOT / "data/signals.json"
    signals = json.loads(signals_path.read_text(encoding="utf-8"))
    container = signals["signals"] if "signals" in signals else signals
    container["sealsq-laes"] = result["signal"]
    signals_path.write_text(json.dumps(signals, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    stocks_path = ROOT / "data/stocks.json"
    stocks = json.loads(stocks_path.read_text(encoding="utf-8"))
    for stock in stocks["stocks"]:
        if stock["id"] == "sealsq-laes":
            stock["reportAsOf"] = DATE
            stock["reportRevision"] = result["stock_updates"]["reportRevision"]
    stocks_path.write_text(json.dumps(stocks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["signal"], ensure_ascii=False))


if __name__ == "__main__":
    main()
