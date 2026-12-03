"""Estimate market-wide and theme money flow from ETF daily bars.

Output: data/market-flows.json (read by assets/js/market-flow.js).

Method (estimate, not reported fund flows):
  For each trading day, the day's traded value (close x volume) is split into
  buying and selling pressure by where the close sits inside the day's range
  (Chaikin money-flow allocation):
      buy  = traded value x (close - low)  / (high - low)
      sell = traded value x (high - close) / (high - low)
  where high/low are widened to the previous close (true range), so gaps count.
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
METHOD = "true-range-close-location-money-flow-v3-equal-weight-baskets"

HISTORY_DAYS = 60
SHORT_WINDOW = 5
LONG_WINDOW = 20
NORMAL_WINDOW = 60      # "usual" traded value for the volume-surge ratio
TREND_LOOKBACK = 10     # days of trend labels kept to measure how long a move has lasted
RATE_SERIES_DAYS = 40   # rolling 5-day inflow rate history per theme

MARKETS = [
    {"id": "us", "label": "米国株", "symbol": "SPY", "proxy": "S&P 500 ETF (SPY)", "currency": "USD"},
    {"id": "jp", "label": "日本株", "symbol": "1306.T", "proxy": "TOPIX連動型ETF (1306)", "currency": "JPY"},
]

# US themes: one liquid US-listed ETF each. `stocks` = related stocks on this site (data/stocks.json ids).
# Equal-weight ETFs are used where the cap-weighted one is dominated by the same mega caps
# (robotics: ROBO instead of BOTZ, cloud: WCLD instead of SKYY) so themes overlap less.
THEMES = [
    {"id": "semiconductor", "short": "半導体", "label": "半導体", "symbol": "SMH", "stocks": ["kioxia-285a", "credo-crdo", "sealsq-laes"]},
    {"id": "software", "short": "AIソフト", "label": "AI・ソフトウェア", "symbol": "IGV", "stocks": ["anthropic-ant", "zeta-global-zeta"]},
    {"id": "cloud", "short": "クラウド", "label": "クラウド", "symbol": "WCLD", "stocks": ["coreweave-crwv"]},
    {"id": "cybersecurity", "short": "サイバー", "label": "サイバーセキュリティ", "symbol": "CIBR", "stocks": ["sealsq-laes", "gorilla-technology-grrr"]},
    {"id": "robotics", "short": "ロボット", "label": "ロボティクス・AI", "symbol": "ROBO", "stocks": ["tesla-tsla"]},
    {"id": "quantum", "short": "量子", "label": "量子コンピュータ", "symbol": "QTUM", "stocks": ["sealsq-laes"]},
    {"id": "fintech", "short": "フィンテック", "label": "フィンテック", "symbol": "FINX", "stocks": ["paycloud-4015"]},
    {"id": "crypto", "short": "暗号資産", "label": "ビットコイン", "symbol": "IBIT", "stocks": []},
    {"id": "internet", "short": "ネット", "label": "インターネット", "symbol": "FDN", "stocks": ["zeta-global-zeta"]},
    {"id": "china-tech", "short": "中国ネット", "label": "中国インターネット", "symbol": "KWEB", "stocks": []},
    {"id": "space", "short": "宇宙", "label": "宇宙", "symbol": "UFO", "stocks": ["rocket-lab-rklb", "ast-spacemobile-asts", "spacex-spcx", "redwire-rdw"]},
    {"id": "defense", "short": "防衛", "label": "防衛・航空", "symbol": "ITA", "stocks": ["redwire-rdw"]},
    {"id": "nuclear", "short": "原子力", "label": "原子力・ウラン", "symbol": "URA", "stocks": ["asp-isotopes-aspi"]},
    {"id": "grid", "short": "電力網", "label": "電力インフラ", "symbol": "GRID", "stocks": ["sumitomo-electric-5802", "furukawa-electric-5801"]},
    {"id": "infrastructure", "short": "インフラ", "label": "米国インフラ", "symbol": "PAVE", "stocks": []},
    {"id": "clean-energy", "short": "クリーン", "label": "クリーンエネルギー", "symbol": "ICLN", "stocks": []},
    {"id": "solar", "short": "太陽光", "label": "太陽光", "symbol": "TAN", "stocks": []},
    {"id": "battery", "short": "EV電池", "label": "EV・リチウム電池", "symbol": "LIT", "stocks": ["tesla-tsla"]},
    {"id": "oil-gas", "short": "石油", "label": "石油・ガス", "symbol": "XLE", "stocks": []},
    {"id": "gold-miners", "short": "金鉱株", "label": "金鉱株", "symbol": "GDX", "stocks": []},
    {"id": "metals-mining", "short": "資源", "label": "金属・鉱業", "symbol": "XME", "stocks": ["asp-isotopes-aspi"]},
    {"id": "biotech", "short": "バイオ", "label": "バイオ", "symbol": "XBI", "stocks": ["abcellera-abcl", "moonlake-mltx"]},
    {"id": "healthcare", "short": "医療", "label": "ヘルスケア", "symbol": "XLV", "stocks": ["eli-lilly-lly"]},
    {"id": "medical-devices", "short": "医療機器", "label": "医療機器", "symbol": "IHI", "stocks": []},
    {"id": "banks", "short": "銀行", "label": "大手銀行", "symbol": "KBE", "stocks": []},
    {"id": "regional-banks", "short": "地銀", "label": "地方銀行", "symbol": "KRE", "stocks": []},
    {"id": "reit", "short": "REIT", "label": "不動産REIT", "symbol": "VNQ", "stocks": []},
    {"id": "homebuilders", "short": "住宅", "label": "住宅建設", "symbol": "ITB", "stocks": []},
    {"id": "retail", "short": "小売", "label": "小売", "symbol": "XRT", "stocks": []},
    {"id": "consumer-staples", "short": "必需品", "label": "生活必需品", "symbol": "XLP", "stocks": []},
    {"id": "utilities", "short": "公益", "label": "公益（電力・ガス）", "symbol": "XLU", "stocks": []},
    {"id": "transport", "short": "運輸", "label": "運輸", "symbol": "IYT", "stocks": []},
]

# Japanese themes: Japanese theme ETFs trade too thinly, so each theme is a basket of liquid
# TSE stocks (the stocks' flows are added together). Site stocks are included where they fit.
THEMES_JP = [
    {"id": "jp-semiconductor", "short": "半導体", "label": "半導体", "members": ["8035.T", "6857.T", "6920.T", "285A.T", "6146.T"], "stocks": ["kioxia-285a"]},
    {"id": "jp-cable-optical", "short": "電線・光", "label": "電線・光通信", "members": ["5801.T", "5802.T", "5803.T"], "stocks": ["furukawa-electric-5801", "sumitomo-electric-5802"]},
    {"id": "jp-components", "short": "電子部品", "label": "電子部品", "members": ["6981.T", "6762.T", "6971.T", "6861.T"], "stocks": ["murata-6981"]},
    {"id": "jp-defense", "short": "防衛", "label": "防衛・重工", "members": ["7011.T", "7012.T", "7013.T"], "stocks": []},
    {"id": "jp-space", "short": "宇宙", "label": "宇宙", "members": ["9348.T", "186A.T"], "stocks": []},
    {"id": "jp-power", "short": "電力・原子力", "label": "電力・原子力", "members": ["9501.T", "9503.T", "9506.T"], "stocks": []},
    {"id": "jp-banks", "short": "銀行", "label": "銀行", "members": ["8306.T", "8316.T", "8411.T"], "stocks": []},
    {"id": "jp-trading", "short": "商社", "label": "総合商社", "members": ["8058.T", "8031.T", "8001.T", "8053.T"], "stocks": []},
    {"id": "jp-auto", "short": "自動車", "label": "自動車", "members": ["7203.T", "7267.T", "7201.T", "6902.T"], "stocks": []},
    {"id": "jp-games", "short": "ゲーム", "label": "ゲーム・エンタメ", "members": ["7974.T", "9697.T", "9684.T", "6758.T"], "stocks": []},
    {"id": "jp-pharma", "short": "医薬品", "label": "医薬品", "members": ["4502.T", "4568.T", "4519.T", "4503.T"], "stocks": []},
    {"id": "jp-realestate", "short": "不動産", "label": "不動産", "members": ["8801.T", "8802.T", "8830.T"], "stocks": []},
    {"id": "jp-internet", "short": "ネット・決済", "label": "ネット・キャッシュレス", "members": ["4385.T", "4755.T", "3994.T", "4015.T"], "stocks": ["paycloud-4015"]},
    {"id": "jp-machinery", "short": "機械", "label": "機械・ロボット", "members": ["6954.T", "6506.T", "6273.T", "6301.T"], "stocks": []},
    {"id": "jp-telecom-ai", "short": "通信・AI投資", "label": "通信・AI投資（ソフトバンクG）", "members": ["9984.T", "9434.T", "9432.T", "9433.T"], "stocks": []},
    {"id": "jp-shipping", "short": "海運", "label": "海運", "members": ["9101.T", "9104.T", "9107.T"], "stocks": []},
    {"id": "jp-retail", "short": "小売", "label": "小売・消費", "members": ["9983.T", "3382.T", "8267.T", "7453.T"], "stocks": []},
    {"id": "jp-insurance", "short": "保険・証券", "label": "保険・証券", "members": ["8766.T", "8725.T", "8604.T", "8601.T"], "stocks": []},
    {"id": "jp-materials", "short": "鉄鋼・非鉄", "label": "鉄鋼・非鉄", "members": ["5401.T", "5411.T", "5713.T", "5706.T"], "stocks": []},
]

# Display names for basket members (theme detail shows each stock's share of traded value).
JP_NAMES = {
    "8035.T": "東京エレクトロン", "6857.T": "アドバンテスト", "6920.T": "レーザーテック", "285A.T": "キオクシア", "6146.T": "ディスコ",
    "5801.T": "古河電工", "5802.T": "住友電工", "5803.T": "フジクラ",
    "6981.T": "村田製作所", "6762.T": "TDK", "6971.T": "京セラ", "6861.T": "キーエンス",
    "7011.T": "三菱重工", "7012.T": "川崎重工", "7013.T": "IHI",
    "9348.T": "ispace", "186A.T": "アストロスケール",
    "9501.T": "東京電力", "9503.T": "関西電力", "9506.T": "東北電力",
    "8306.T": "三菱UFJ", "8316.T": "三井住友", "8411.T": "みずほ",
    "8058.T": "三菱商事", "8031.T": "三井物産", "8001.T": "伊藤忠", "8053.T": "住友商事",
    "7203.T": "トヨタ", "7267.T": "ホンダ", "7201.T": "日産", "6902.T": "デンソー",
    "7974.T": "任天堂", "9697.T": "カプコン", "9684.T": "スクエニ", "6758.T": "ソニー",
    "4502.T": "武田薬品", "4568.T": "第一三共", "4519.T": "中外製薬", "4503.T": "アステラス",
    "8801.T": "三井不動産", "8802.T": "三菱地所", "8830.T": "住友不動産",
    "4385.T": "メルカリ", "4755.T": "楽天", "3994.T": "マネーフォワード", "4015.T": "ペイクラウド",
    "9984.T": "ソフトバンクG", "9434.T": "ソフトバンク", "9432.T": "NTT", "9433.T": "KDDI",
    "9101.T": "日本郵船", "9104.T": "商船三井", "9107.T": "川崎汽船",
    "9983.T": "ファーストリテイリング", "3382.T": "セブン&アイ", "8267.T": "イオン", "7453.T": "良品計画",
    "8766.T": "東京海上", "8725.T": "MS&AD", "8604.T": "野村HD", "8601.T": "大和証券",
    "5401.T": "日本製鉄", "5411.T": "JFE", "5713.T": "住友金属鉱山", "5706.T": "三井金属",
    "6954.T": "ファナック", "6506.T": "安川電機", "6273.T": "SMC", "6301.T": "コマツ",
}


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


def daily_flows(bars: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Split each day's traded value into buy/sell pressure.

    The close's position is measured inside the *true range* (the day's range widened to the
    previous close), so a day that gapped down and recovered a little counts as selling, not
    buying, and a gap up that held counts as buying.
    """
    flows = []
    for prev, bar in zip(bars, bars[1:]):
        value = bar["close"] * bar["volume"]
        high = max(bar["high"], prev["close"])
        low = min(bar["low"], prev["close"])
        spread = high - low
        buy = value / 2 if spread <= 0 else value * (bar["close"] - low) / spread
        flows.append({"date": bar["date"], "buy": buy, "sell": value - buy, "value": value})
    return flows


def combine_flows(members: list[list[dict[str, Any]]], equal_weight: bool = False) -> list[dict[str, Any]]:
    """Add the flows of a basket's members on the dates all of them traded.

    With equal_weight, each member is scaled so its average daily traded value equals the
    basket's average member. One heavily traded stock (e.g. Kioxia in Japanese semis) then
    counts as one stock, not as most of the theme, while the basket's total size is kept.
    """
    if not members:
        return []
    common = set(f["date"] for f in members[0])
    for flows in members[1:]:
        common &= set(f["date"] for f in flows)
    weights = [1.0] * len(members)
    if equal_weight:
        averages = [sum(f["value"] for f in flows if f["date"] in common) / max(1, len(common)) for flows in members]
        mean = sum(averages) / len(averages)
        weights = [mean / avg if avg else 0.0 for avg in averages]
    totals: dict[str, dict[str, Any]] = {}
    for weight, flows in zip(weights, members):
        for f in flows:
            if f["date"] in common:
                t = totals.setdefault(f["date"], {"date": f["date"], "buy": 0.0, "sell": 0.0, "value": 0.0})
                t["buy"] += f["buy"] * weight
                t["sell"] += f["sell"] * weight
                t["value"] += f["value"] * weight
    return [totals[d] for d in sorted(totals)]


def member_breakdown(codes: list[str], members: list[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Each member's share of the basket's actual (unweighted) traded value over the last 5 days."""
    rows = []
    for code, flows in zip(codes, members):
        part = flows[-SHORT_WINDOW:]
        value = sum(f["value"] for f in part)
        net = sum(f["buy"] - f["sell"] for f in part)
        rows.append({"code": code.removesuffix(".T"), "name": JP_NAMES.get(code, code.removesuffix(".T")), "value": value, "net": net})
    total = sum(r["value"] for r in rows) or 1.0
    out = [{"code": r["code"], "name": r["name"], "valueShare": round(r["value"] / total * 100, 1),
            "flowRatio5d": round(r["net"] / r["value"], 4) if r["value"] else 0.0} for r in rows]
    return sorted(out, key=lambda r: -r["valueShare"])


def window_stats(flows: list[dict[str, Any]], days: int) -> dict[str, float]:
    part = flows[-days:]
    buy = sum(f["buy"] for f in part)
    sell = sum(f["sell"] for f in part)
    total = buy + sell
    return {"net": buy - sell, "buyRatio": buy / total if total else 0.5, "flowRatio": (buy - sell) / total if total else 0.0}


def flow_series(flows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    series = []
    cumulative = 0.0
    for f in flows[-HISTORY_DAYS:]:
        net = f["buy"] - f["sell"]
        cumulative += net
        series.append({"date": f["date"], "net": round(net), "cumulative": round(cumulative)})
    return series


def rate_series(flows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rolling 5-day inflow rate (net / traded value) for the last RATE_SERIES_DAYS days."""
    out = []
    for end in range(max(SHORT_WINDOW, len(flows) - RATE_SERIES_DAYS + 1), len(flows) + 1):
        out.append({"date": flows[end - 1]["date"], "rate": round(window_stats(flows[:end], SHORT_WINDOW)["flowRatio"], 4)})
    return out


def volume_surge(flows: list[dict[str, Any]]) -> float | None:
    """Average traded value of the last 5 days ÷ the usual (the 60 days before)."""
    recent = flows[-SHORT_WINDOW:]
    normal = flows[-(SHORT_WINDOW + NORMAL_WINDOW):-SHORT_WINDOW]
    if len(normal) < LONG_WINDOW:
        return None
    usual = sum(f["value"] for f in normal) / len(normal)
    return round(sum(f["value"] for f in recent) / len(recent) / usual, 3) if usual else None


def build_market(spec: dict[str, Any], bars: list[dict[str, Any]]) -> dict[str, Any]:
    flows = daily_flows(bars)
    short = window_stats(flows, SHORT_WINDOW)
    long = window_stats(flows, LONG_WINDOW)
    return {
        **spec,
        "asOf": flows[-1]["date"],
        "net5d": round(short["net"]),
        "flowRatio5d": round(short["flowRatio"], 4),
        "net20d": round(long["net"]),
        "flowRatio20d": round(long["flowRatio"], 4),
        "flowPercentile5d": flow_percentile(flows),
        "series": flow_series(flows),
    }


def flow_percentile(flows: list[dict[str, Any]]) -> float | None:
    """Where the latest 5-day inflow rate sits among every 5-day window in the fetched history
    (about 6 months): 0 = the most selling, 1 = the most buying. Tells whether a reading is unusual."""
    rates = [window_stats(flows[:end], SHORT_WINDOW)["flowRatio"] for end in range(SHORT_WINDOW, len(flows) + 1)]
    if len(rates) < 40:
        return None
    current = rates[-1]
    return round(sum(1 for r in rates if r <= current) / len(rates), 3)


def inflow_share(themes: list[dict[str, Any]], key: str, out: str) -> None:
    """Share of the total net inflow (themes with outflow count as 0)."""
    total = sum(max(0, theme[key]) for theme in themes)
    for theme in themes:
        theme[out] = round(max(0, theme[key]) / total * 100, 2) if total > 0 else 0.0


def trend_label(now: float, prior: float, rel_accel: float) -> str:
    """Momentum of a theme vs the other themes.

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


def align_theme_dates(results, errors: dict[str, str], key: str = "symbol"):
    """Make every theme end on the same trading day so 5-day windows compare like with like.

    `results` is a list of (spec, flows). Yahoo can leave the latest close empty for a few hours
    after the close, so one ETF may end a day earlier than the rest. Use the most common last
    date: trim themes that run past it and drop (as an error) themes that end before it.
    """
    if not results:
        return results
    counts: dict[str, int] = {}
    for _, flows in results:
        counts[flows[-1]["date"]] = counts.get(flows[-1]["date"], 0) + 1
    target = max(counts, key=lambda d: (counts[d], d))
    aligned = []
    for spec, flows in results:
        trimmed = [f for f in flows if f["date"] <= target]
        if trimmed and trimmed[-1]["date"] == target and len(trimmed) >= LONG_WINDOW + SHORT_WINDOW + TREND_LOOKBACK:
            aligned.append((spec, trimmed))
        else:
            errors[spec.get(key) or spec["id"]] = f"skipped: data ends {flows[-1]['date']}, others end {target}"
    return aligned


def accel_at(flows: list[dict[str, Any]], back: int) -> tuple[float, float, float]:
    """(rate now, rate prior, change) for the window ending `back` days before the latest."""
    upto = flows[: len(flows) - back] if back else flows
    now = window_stats(upto, SHORT_WINDOW)["flowRatio"]
    prior = window_stats(upto[:-SHORT_WINDOW], LONG_WINDOW)["flowRatio"]
    return now, prior, now - prior


def theme_baseline(themes: list[dict[str, Any]]) -> dict[str, float]:
    return {
        "flowRatio5d": round(median([t["flowRatio5d"] for t in themes]), 4),
        "flowRatioPrior20d": round(median([t["flowRatioPrior20d"] for t in themes]), 4),
        "flowAccel": round(median([t["flowAccel"] for t in themes]), 4),
    }


def build_themes(results: list[tuple[dict[str, Any], list[dict[str, Any]]]], currency: str = "USD") -> list[dict[str, Any]]:
    # Trend labels for each of the last TREND_LOOKBACK days, each judged against that day's median.
    history: dict[str, list[str]] = {spec["id"]: [] for spec, _ in results}
    for back in range(TREND_LOOKBACK - 1, -1, -1):
        points = {spec["id"]: accel_at(flows, back) for spec, flows in results}
        base = median([p[2] for p in points.values()])
        for theme_id, (now, prior, accel) in points.items():
            history[theme_id].append(trend_label(now, prior, accel - base))
    bench_accel = median([accel_at(flows, 0)[2] for _, flows in results])

    themes = []
    for spec, flows in results:
        short = window_stats(flows, SHORT_WINDOW)
        long = window_stats(flows, LONG_WINDOW)
        now, prior, accel = accel_at(flows, 0)
        rel_accel = accel - bench_accel
        labels = history[spec["id"]]
        group = {"new": "up", "accelerating": "up", "fading": "down", "reversing": "down"}.get(labels[-1], "flat")
        streak = 0
        for label in reversed(labels):
            if {"new": "up", "accelerating": "up", "fading": "down", "reversing": "down"}.get(label, "flat") != group:
                break
            streak += 1
        surge = volume_surge(flows)
        public = {k: v for k, v in spec.items() if k != "members"}
        themes.append({
            **public,
            "currency": currency,
            "asOf": flows[-1]["date"],
            "valueDaily5d": round(sum(f["value"] for f in flows[-SHORT_WINDOW:]) / SHORT_WINDOW),
            "buyRatio5d": round(short["buyRatio"], 4),
            "flowRatio5d": round(short["flowRatio"], 4),
            "net5d": round(short["net"]),
            "net20d": round(long["net"]),
            "flowRatio20d": round(long["flowRatio"], 4),
            "flowRatioPrior20d": round(prior, 4),
            "flowAccel": round(accel, 4),
            "flowAccelVsThemes": round(rel_accel, 4),
            "trend": labels[-1],
            "trendStreak": streak,
            "trendHistory": labels,
            "volumeSurge": surge,
            # Attention: trading well above usual while money is coming in.
            "attention": bool(surge and surge >= 1.5 and short["flowRatio"] >= 0.1),
            "series": flow_series(flows),
            "rateSeries": rate_series(flows),
        })
    inflow_share(themes, "net5d", "share")
    themes.sort(key=lambda t: t["net5d"], reverse=True)
    return themes


# Whole-market traded value for Japan (the 100% of the Japanese theme bar). JPX publishes the
# day's auction turnover per market in these small JSON files (millions of yen), the closing
# figure at about 18:15 JST, together with the previous five business days.
JPX_STATUS_URL = "https://www.jpx.co.jp/market/indices/indices_status3{suffix}.txt"
JPX_MARKETS = ("MarketPrime", "MarketStandard", "MarketGrowth")


def parse_jpx_status(text: str, stamp: str) -> dict[str, Any] | None:
    """One JPX status file → {date, value} in yen, or None unless it is the day's closing figure."""
    stamp = stamp.strip()
    if len(stamp) != 12 or stamp[8:] < "1500":  # 12:00 files hold the morning session only
        return None
    stocks = json.loads(text).get("Stocks") or {}
    total = 0.0
    for key in JPX_MARKETS:
        raw = str((stocks.get(key) or {}).get("turnover", "")).replace(",", "")
        try:
            total += float(raw) * 1e6
        except ValueError:
            return None
    return {"date": f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}", "value": total}


def fetch_jpx_text(suffix: str) -> str:
    request = Request(JPX_STATUS_URL.format(suffix=suffix), headers={"User-Agent": "Mozilla/5.0 (compatible; SiM-Market-Lab/1.0)"})
    with urlopen(request, timeout=25) as response:
        return response.read().decode("utf-8-sig")


def raw_value_by_date(members: list[list[dict[str, Any]]]) -> dict[str, float]:
    """A basket's actual (unweighted) traded value per day."""
    totals: dict[str, float] = {}
    for flows in members:
        for f in flows:
            totals[f["date"]] = totals.get(f["date"], 0.0) + f["value"]
    return totals


def fetch_jp_market_value(as_of: str | None, errors: dict[str, str]) -> dict[str, Any] | None:
    """Average daily turnover of the TSE (Prime + Standard + Growth) over the 5 days ending as_of."""
    days: dict[str, float] = {}
    for suffix in ["", ".1", ".2", ".3", ".4", ".5"]:
        try:
            stamp = fetch_jpx_text(f"{suffix}.time")
            day = parse_jpx_status(fetch_jpx_text(suffix), stamp)
        except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
            errors[f"jpx{suffix or '.0'}"] = f"{type(exc).__name__}: {exc}"
            continue
        if day:
            days[day["date"]] = day["value"]
    dates = sorted(d for d in days if not as_of or d <= as_of)[-SHORT_WINDOW:]
    if len(dates) < 3:
        return None
    return {
        "label": "東証全体",
        "valueDaily5d": round(sum(days[d] for d in dates) / len(dates)),
        "days": len(dates),
        "from": dates[0],
        "dates": dates,
        "asOf": dates[-1],
        "source": "日本取引所グループ（JPX）株式市況（プライム・スタンダード・グロースの立会内売買代金）",
    }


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


def build_theme_set(raw, errors: dict[str, str], minimum: int, previous: dict[str, Any], key: str, currency: str):
    """Align, build and fall back to the previous set when too few themes were fetched."""
    aligned = align_theme_dates(raw, errors)
    if len(aligned) >= minimum:
        themes = build_themes(aligned, currency)
        return themes, theme_baseline(themes), "ok"
    return previous.get(key) or [], previous.get(f"{key}Baseline") or previous.get("themeBaseline" if key == "themes" else ""), "stale"


def main() -> int:
    previous = json.loads(OUTPUT_PATH.read_text(encoding="utf-8")) if OUTPUT_PATH.exists() else {}
    errors: dict[str, str] = {}
    market_results = fetch_all(MARKETS, previous, errors)

    markets = [build_market(spec, bars) for spec, bars in market_results]
    # Keep the last valid market panel if a fetch failed, marked stale.
    fetched_ids = {m["id"] for m in markets}
    for old in previous.get("markets") or []:
        if old.get("id") not in fetched_ids:
            markets.append({**old, "status": "stale"})
    order = {spec["id"]: i for i, spec in enumerate(MARKETS)}
    markets.sort(key=lambda m: order.get(m["id"], 99))

    # US themes (one ETF each).
    us_raw = [(spec, daily_flows(bars)) for spec, bars in fetch_all(THEMES, previous, errors)]
    themes, baseline, themes_status = build_theme_set(us_raw, errors, max(3, len(THEMES) - 2), previous, "themes", "USD")

    # Japanese themes (stock baskets). A basket needs at least two members.
    symbols = sorted({sym for theme in THEMES_JP for sym in theme["members"]})
    member_flows = {spec["symbol"]: daily_flows(bars) for spec, bars in fetch_all([{"symbol": s} for s in symbols], previous, errors)}
    jp_raw = []
    raw_daily: dict[str, dict[str, float]] = {}
    for spec in THEMES_JP:
        codes = [s for s in spec["members"] if s in member_flows]
        got = [member_flows[s] for s in codes]
        if len(got) >= 2:
            combined = combine_flows(got, equal_weight=True)
            if combined:
                jp_raw.append(({**spec, "symbol": "・".join(c.removesuffix(".T") for c in codes),
                                "weighting": "equal", "breakdown": member_breakdown(codes, got),
                                "valueDailyRaw5d": round(sum(f["value"] for flows in got for f in flows[-SHORT_WINDOW:]) / SHORT_WINDOW)}, combined))
            raw_daily[spec["id"]] = raw_value_by_date(got)
        else:
            errors[spec["id"]] = "skipped: fewer than 2 members fetched"
    themes_jp, baseline_jp, themes_jp_status = build_theme_set(jp_raw, errors, max(3, len(THEMES_JP) - 3), previous, "themesJp", "JPY")
    jp_as_of = themes_jp[0]["asOf"] if themes_jp else None
    jp_market_value = fetch_jp_market_value(jp_as_of, errors)
    if jp_market_value is None and (previous.get("jpMarketValue") or {}).get("asOf") == jp_as_of:
        jp_market_value = {**previous["jpMarketValue"], "status": "stale"}
    if jp_market_value and jp_market_value.get("dates"):
        # Measure each theme over exactly the market total's days, so the shares compare like with like
        # even when JPX's closing figure for the latest day is not out yet.
        for theme in themes_jp:
            daily = raw_daily.get(theme["id"]) or {}
            if all(d in daily for d in jp_market_value["dates"]):
                theme["valueDailyRaw5d"] = round(sum(daily[d] for d in jp_market_value["dates"]) / len(jp_market_value["dates"]))

    output = {
        "schemaVersion": 2,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "source": SOURCE_NAME,
        "method": METHOD,
        "windows": {"history": HISTORY_DAYS, "short": SHORT_WINDOW, "long": LONG_WINDOW, "normal": NORMAL_WINDOW, "trendLookback": TREND_LOOKBACK},
        "errorCount": len(errors),
        "errors": errors,
        "markets": markets,
        "themesStatus": themes_status,
        "themes": themes,
        "themeBaseline": baseline,
        "themesJpStatus": themes_jp_status,
        "themesJp": themes_jp,
        "themesJpBaseline": baseline_jp,
        "jpMarketValue": jp_market_value,
    }
    with OUTPUT_PATH.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(output, handle, ensure_ascii=False, separators=(",", ":"))
        handle.write("\n")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
