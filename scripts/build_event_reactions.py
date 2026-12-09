"""Build the post-announcement reaction guide (v6.2 rule 05 §7 D).

Reads confirmed past earnings dates from data/report-inputs/earnings-dates-*.json,
fetches daily closes for each stock and its benchmark, and writes
data/event-reactions.json. The result is a separate "発表直後の値動き目安". It is
never mixed into the model-based catalyst ranges and never changes signals.

Abnormal return = stock return − benchmark return over the window from the close
of the last trading day before the announcement date to the close of the first
trading day after it.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import statistics
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{}?range=5y&interval=1d"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; SiMMarketLab/1.0; static research site)"}


def fetch(symbol: str) -> dict[dt.date, float]:
    url = CHART.format(urllib.parse.quote(symbol))
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=30) as response:
        result = json.load(response)["chart"]["result"][0]
    offset = result["meta"].get("gmtoffset", 0)
    closes = result["indicators"].get("adjclose", [{}])[0].get("adjclose") or result["indicators"]["quote"][0]["close"]
    series = {}
    for stamp, close in zip(result["timestamp"], closes):
        if close is not None:
            series[dt.datetime.fromtimestamp(stamp + offset, dt.timezone.utc).date()] = float(close)
    return series


def window(series: dict[dt.date, float], day: dt.date):
    days = sorted(series)
    before = [d for d in days if d < day]
    after = [d for d in days if d > day]
    if not before or not after:
        return None
    return before[-1], after[0]


def build(inputs: Path) -> dict:
    spec = json.loads(inputs.read_text(encoding="utf-8"))
    cache: dict[str, dict[dt.date, float]] = {}

    def series(symbol: str):
        if symbol not in cache:
            cache[symbol] = fetch(symbol)
        return cache[symbol]

    stocks = {}
    for stock_id, item in spec["stocks"].items():
        currency = "JPY" if item["symbol"].endswith(".T") else "USD"
        bench_symbol = spec["benchmarks"][currency]
        prices, bench = series(item["symbol"]), series(bench_symbol)
        events = []
        for text in item["dates"]:
            day = dt.date.fromisoformat(text)
            span = window(prices, day)
            if span is None or span[0] not in bench or span[1] not in bench:
                continue
            start, end = span
            stock_ret = (prices[end] / prices[start] - 1) * 100
            bench_ret = (bench[end] / bench[start] - 1) * 100
            events.append({
                "announcement_date": text,
                "window_start": start.isoformat(),
                "window_end": end.isoformat(),
                "stock_return_pct": round(stock_ret, 2),
                "benchmark_return_pct": round(bench_ret, 2),
                "abnormal_return_pct": round(stock_ret - bench_ret, 2),
            })
        values = [e["abnormal_return_pct"] for e in events]
        enough = len(values) >= spec["minimum_events"]
        stocks[stock_id] = {
            "symbol": item["symbol"],
            "benchmark": bench_symbol,
            "source": item["source"],
            "status": "AVAILABLE" if enough else "INSUFFICIENT",
            "event_count": len(values),
            "max_up_pct": max(values) if enough else None,
            "max_down_pct": min(values) if enough else None,
            "median_abs_pct": round(statistics.median(abs(v) for v in values), 2) if enough else None,
            "up_count": sum(v > 0 for v in values),
            "down_count": sum(v < 0 for v in values),
            "events": events,
        }
    return {
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "inputs": inputs.relative_to(ROOT).as_posix(),
        "method": "決算発表日の前営業日終値から翌営業日終値までの2営業日の株価騰落率から、同じ期間の指数（米国株はS&P500、日本株は日経平均）の騰落率を引いた超過リターン。",
        "caution": "過去の決算発表直後の値動きの目安で、次回の値動きの予測ではない。当方モデルの価値幅とは別に表示し、合算しない。",
        "minimum_events": spec["minimum_events"],
        "stocks": stocks,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, default=sorted((ROOT / "data/report-inputs").glob("earnings-dates-*.json"))[-1])
    parser.add_argument("--output", type=Path, default=ROOT / "data/event-reactions.json")
    args = parser.parse_args()
    data = build(args.inputs.resolve())
    args.output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for stock_id, item in data["stocks"].items():
        print(stock_id, item["status"], item["event_count"], item["max_down_pct"], item["max_up_pct"], item["median_abs_pct"])


if __name__ == "__main__":
    main()
