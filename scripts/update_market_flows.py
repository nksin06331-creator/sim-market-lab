"""Estimate market-wide and theme money flow from ETF daily bars.

Output: data/market-flows.json (read by assets/js/market-flow.js).

Method (estimate, not reported fund flows):
  For each trading day, the day's traded value (close x volume) is split into
  buying and selling pressure by where the close sits inside the day's range
  (Chaikin money-flow allocation):
      buy  = traded value x (close - low)  / (high - low)
      sell = traded value x (high - close) / (high - low)
      net  = buy - sell
  Positive net means money flowed in on balance, negative means it flowed out.

  Market panel: broad-market ETFs (S&P 500 for the US, TOPIX for Japan).
  Theme bar: the estimated net inflow of ~30 US-listed theme ETFs over the
  last 5 trading days. Total inflow across the themes that took in money = 100;
  each inflow theme's share is its slice of that money, so the themes money is
  moving into clearly widen. Themes with net outflow get 0 and are listed as
  outflows. Larger ETFs move more money, so big themes (e.g. semiconductors)
  naturally take bigger slices.

These figures are informational and never feed report signals.
"""

from __future__ import annotations

import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT / "data" / "market-flows.json"
SOURCE_NAME = "Yahoo Finance chart endpoint (ETF daily bars, provisional)"
METHOD = "etf-close-location-money-flow-v1"

HISTORY_DAYS = 60
SHORT_WINDOW = 5
LONG_WINDOW = 20

MARKETS = [
    {"id": "us", "label": "米国株", "symbol": "SPY", "proxy": "S&P 500 ETF (SPY)", "currency": "USD"},
    {"id": "jp", "label": "日本株", "symbol": "1306.T", "proxy": "TOPIX連動型ETF (1306)", "currency": "JPY"},
]

THEMES = [
    {"id": "semiconductor", "short": "半導体", "label": "半導体", "symbol": "SMH"},
    {"id": "software", "short": "AIソフト", "label": "AI・ソフトウェア", "symbol": "IGV"},
    {"id": "cloud", "short": "クラウド", "label": "クラウド", "symbol": "SKYY"},
    {"id": "cybersecurity", "short": "サイバー", "label": "サイバーセキュリティ", "symbol": "CIBR"},
    {"id": "robotics", "short": "ロボット", "label": "ロボティクス・AI", "symbol": "BOTZ"},
    {"id": "quantum", "short": "量子", "label": "量子コンピュータ", "symbol": "QTUM"},
    {"id": "fintech", "short": "フィンテック", "label": "フィンテック", "symbol": "FINX"},
    {"id": "crypto", "short": "暗号資産", "label": "ビットコイン", "symbol": "IBIT"},
    {"id": "internet", "short": "ネット", "label": "インターネット", "symbol": "FDN"},
    {"id": "china-tech", "short": "中国ネット", "label": "中国インターネット", "symbol": "KWEB"},
    {"id": "space", "short": "宇宙", "label": "宇宙", "symbol": "UFO"},
    {"id": "defense", "short": "防衛", "label": "防衛・航空", "symbol": "ITA"},
    {"id": "nuclear", "short": "原子力", "label": "原子力・ウラン", "symbol": "URA"},
    {"id": "grid", "short": "電力網", "label": "電力インフラ", "symbol": "GRID"},
    {"id": "infrastructure", "short": "インフラ", "label": "米国インフラ", "symbol": "PAVE"},
    {"id": "clean-energy", "short": "クリーン", "label": "クリーンエネルギー", "symbol": "ICLN"},
    {"id": "solar", "short": "太陽光", "label": "太陽光", "symbol": "TAN"},
    {"id": "battery", "short": "EV電池", "label": "EV・リチウム電池", "symbol": "LIT"},
    {"id": "oil-gas", "short": "石油", "label": "石油・ガス", "symbol": "XLE"},
    {"id": "gold-miners", "short": "金鉱株", "label": "金鉱株", "symbol": "GDX"},
    {"id": "metals-mining", "short": "資源", "label": "金属・鉱業", "symbol": "XME"},
    {"id": "biotech", "short": "バイオ", "label": "バイオ", "symbol": "XBI"},
    {"id": "healthcare", "short": "医療", "label": "ヘルスケア", "symbol": "XLV"},
    {"id": "medical-devices", "short": "医療機器", "label": "医療機器", "symbol": "IHI"},
    {"id": "banks", "short": "銀行", "label": "大手銀行", "symbol": "KBE"},
    {"id": "regional-banks", "short": "地銀", "label": "地方銀行", "symbol": "KRE"},
    {"id": "reit", "short": "REIT", "label": "不動産REIT", "symbol": "VNQ"},
    {"id": "homebuilders", "short": "住宅", "label": "住宅建設", "symbol": "ITB"},
    {"id": "retail", "short": "小売", "label": "小売", "symbol": "XRT"},
    {"id": "consumer-staples", "short": "必需品", "label": "生活必需品", "symbol": "XLP"},
    {"id": "utilities", "short": "公益", "label": "公益（電力・ガス）", "symbol": "XLU"},
    {"id": "transport", "short": "運輸", "label": "運輸", "symbol": "IYT"},
]


def finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def fetch_bars(symbol: str) -> list[dict[str, Any]]:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(symbol, safe='')}?range=6mo&interval=1d"
    request = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; SiM-Market-Lab/1.0)", "Accept": "application/json"})
    with urlopen(request, timeout=25) as response:
        payload = json.load(response)
    chart = payload.get("chart") or {}
    if chart.get("error"):
        raise ValueError(str(chart["error"]))
    result = (chart.get("result") or [None])[0]
    if not result:
        raise ValueError("no chart result")
    rows = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    bars = []
    for i, ts in enumerate(result.get("timestamp") or []):
        values = [finite((rows.get(key) or [None] * (i + 1))[i]) for key in ("high", "low", "close", "volume")]
        if any(v is None for v in values):
            continue
        high, low, close, volume = values
        if volume <= 0:
            continue
        bars.append({"date": datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat(), "high": high, "low": low, "close": close, "volume": volume})
    # The scheduled run can start while a market is still trading. A half-finished day would
    # distort the flow split, so drop the last bar until its regular session has closed.
    session_end = finite((((result.get("meta") or {}).get("currentTradingPeriod") or {}).get("regular") or {}).get("end"))
    if bars and session_end and time.time() < session_end:
        session_date = datetime.fromtimestamp(session_end, tz=timezone.utc).date().isoformat()
        if bars[-1]["date"] == session_date:
            bars.pop()
    if len(bars) < LONG_WINDOW:
        raise ValueError(f"not enough bars ({len(bars)})")
    return bars


def split_flow(bar: dict[str, Any]) -> tuple[float, float]:
    value = bar["close"] * bar["volume"]
    spread = bar["high"] - bar["low"]
    if spread <= 0:
        return value / 2, value / 2
    buy = value * (bar["close"] - bar["low"]) / spread
    return buy, value - buy


def window_stats(bars: list[dict[str, Any]], days: int) -> dict[str, float]:
    buy = sell = 0.0
    for bar in bars[-days:]:
        b, s = split_flow(bar)
        buy += b
        sell += s
    total = buy + sell
    return {"net": buy - sell, "buyRatio": buy / total if total else 0.5, "flowRatio": (buy - sell) / total if total else 0.0}


def flow_series(bars: list[dict[str, Any]], with_close: bool = True) -> list[dict[str, Any]]:
    series = []
    cumulative = 0.0
    for bar in bars[-HISTORY_DAYS:]:
        buy, sell = split_flow(bar)
        cumulative += buy - sell
        point = {"date": bar["date"], "net": round(buy - sell), "cumulative": round(cumulative)}
        if with_close:
            point["close"] = round(bar["close"], 4)
        series.append(point)
    return series


def build_market(spec: dict[str, Any], bars: list[dict[str, Any]]) -> dict[str, Any]:
    series = flow_series(bars)
    short = window_stats(bars, SHORT_WINDOW)
    long = window_stats(bars, LONG_WINDOW)
    return {
        **spec,
        "asOf": bars[-1]["date"],
        "net5d": round(short["net"]),
        "flowRatio5d": round(short["flowRatio"], 4),
        "net20d": round(long["net"]),
        "flowRatio20d": round(long["flowRatio"], 4),
        "series": series,
    }


def inflow_share(themes: list[dict[str, Any]], key: str, out: str) -> None:
    """Share of the total net inflow (themes with outflow count as 0)."""
    total = sum(max(0, theme[key]) for theme in themes)
    for theme in themes:
        theme[out] = round(max(0, theme[key]) / total * 100, 2) if total > 0 else 0.0


def trend_label(now: float, prior: float, rel_accel: float) -> str:
    """Momentum of a theme vs the market.

    rate = net flow / traded value (size-neutral, -1..1), last 5 days vs the 20 days before.
    rel_accel = the theme's change in rate minus the median change across all themes, so a
    market-wide swing does not make every theme look like a new trend; what is left is
    rotation between themes.
      new         : was flat/outflow (<= 0), now clearly inflow (>= +10%) and rose >= 15 points more than the median theme
      accelerating: inflow now and rate rose >= 15 points more than the median theme
      reversing   : was inflow, now clearly outflow (<= -10%)
      fading      : rate fell >= 15 points relative to the median theme
      steady      : otherwise
    """
    if prior <= 0 and now >= 0.10 and rel_accel >= 0.15:
        return "new"
    if prior > 0 and now <= -0.10:
        return "reversing"
    if now > 0 and rel_accel >= 0.15:
        return "accelerating"
    if rel_accel <= -0.15:
        return "fading"
    return "steady"


def median(values: list[float]) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    mid = len(ordered) // 2
    return ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2


def align_theme_dates(results, errors: dict[str, str]):
    """Make every theme end on the same trading day so 5-day windows compare like with like.

    Yahoo can leave the latest close empty for a few hours after the close, so one ETF may
    end a day earlier than the rest. Use the most common last date: trim themes that run
    past it and drop (as an error) themes that end before it.
    """
    if not results:
        return results
    counts: dict[str, int] = {}
    for _, bars in results:
        counts[bars[-1]["date"]] = counts.get(bars[-1]["date"], 0) + 1
    target = max(counts, key=lambda d: (counts[d], d))
    aligned = []
    for spec, bars in results:
        trimmed = [bar for bar in bars if bar["date"] <= target]
        if trimmed and trimmed[-1]["date"] == target and len(trimmed) >= LONG_WINDOW + SHORT_WINDOW:
            aligned.append((spec, trimmed))
        else:
            errors[spec["symbol"]] = f"skipped: data ends {bars[-1]['date']}, others end {target}"
    return aligned


def theme_baseline(themes: list[dict[str, Any]]) -> dict[str, float]:
    return {
        "flowRatio5d": round(median([t["flowRatio5d"] for t in themes]), 4),
        "flowRatioPrior20d": round(median([t["flowRatioPrior20d"] for t in themes]), 4),
        "flowAccel": round(median([t["flowAccel"] for t in themes]), 4),
    }


def build_themes(results: list[tuple[dict[str, Any], list[dict[str, Any]]]]) -> list[dict[str, Any]]:
    bench_accel = median([
        window_stats(bars, SHORT_WINDOW)["flowRatio"] - window_stats(bars[:-SHORT_WINDOW], LONG_WINDOW)["flowRatio"]
        for _, bars in results
    ])
    themes = []
    for spec, bars in results:
        short = window_stats(bars, SHORT_WINDOW)
        long = window_stats(bars, LONG_WINDOW)
        prior = window_stats(bars[:-SHORT_WINDOW], LONG_WINDOW)
        accel = short["flowRatio"] - prior["flowRatio"]
        rel_accel = accel - bench_accel
        themes.append({
            **spec,
            "currency": "USD",
            "asOf": bars[-1]["date"],
            "buyRatio5d": round(short["buyRatio"], 4),
            "flowRatio5d": round(short["flowRatio"], 4),
            "net5d": round(short["net"]),
            "net20d": round(long["net"]),
            "flowRatio20d": round(long["flowRatio"], 4),
            "flowRatioPrior20d": round(prior["flowRatio"], 4),
            "flowAccel": round(accel, 4),
            "flowAccelVsThemes": round(rel_accel, 4),
            "trend": trend_label(short["flowRatio"], prior["flowRatio"], rel_accel),
            "series": flow_series(bars, with_close=False),
        })
    inflow_share(themes, "net5d", "share")
    themes.sort(key=lambda t: t["net5d"], reverse=True)
    return themes


def fetch_all(specs: list[dict[str, Any]], previous: dict[str, Any], errors: dict[str, str]):
    ok = []
    for spec in specs:
        try:
            ok.append((spec, fetch_bars(spec["symbol"])))
            print(f"fetched {spec['symbol']}")
        except (HTTPError, URLError, TimeoutError, ValueError, KeyError, json.JSONDecodeError) as error:
            errors[spec["symbol"]] = f"{type(error).__name__}: {error}"
            print(f"failed {spec['symbol']}: {error}", file=sys.stderr)
        time.sleep(0.4)
    return ok


def main() -> int:
    previous = json.loads(OUTPUT_PATH.read_text(encoding="utf-8")) if OUTPUT_PATH.exists() else {}
    errors: dict[str, str] = {}
    market_results = fetch_all(MARKETS, previous, errors)
    theme_results = align_theme_dates(fetch_all(THEMES, previous, errors), errors)

    markets = [build_market(spec, bars) for spec, bars in market_results]
    # Keep the last valid market panel if a fetch failed, marked stale.
    fetched_ids = {m["id"] for m in markets}
    for old in previous.get("markets") or []:
        if old.get("id") not in fetched_ids:
            markets.append({**old, "status": "stale"})
    order = {spec["id"]: i for i, spec in enumerate(MARKETS)}
    markets.sort(key=lambda m: order.get(m["id"], 99))

    # The theme bar must be internally consistent, so keep the previous bar unless at least
    # most themes were fetched in this run.
    if len(theme_results) >= max(3, len(THEMES) - 2):
        themes = build_themes(theme_results)
        themes_status = "ok"
        baseline = theme_baseline(themes)
    else:
        themes = previous.get("themes") or []
        themes_status = "stale"
        baseline = previous.get("themeBaseline")

    output = {
        "schemaVersion": 1,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "source": SOURCE_NAME,
        "method": METHOD,
        "windows": {"history": HISTORY_DAYS, "short": SHORT_WINDOW, "long": LONG_WINDOW},
        "errorCount": len(errors),
        "errors": errors,
        "markets": markets,
        "themesStatus": themes_status,
        "themes": themes,
        "themeBaseline": baseline,
    }
    with OUTPUT_PATH.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(output, handle, ensure_ascii=False, separators=(",", ":"))
        handle.write("\n")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
