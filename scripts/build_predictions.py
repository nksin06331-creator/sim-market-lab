#!/usr/bin/env python3
"""Build the public prediction board from an xlsx export of the private sheet.

Only prediction outputs and their outcomes are published. Everything that shows
how a prediction is made (scores, reasoning, conditions, implied volatility,
option plans, SNS signals, budgets, holdings, sources, review notes) is left out.

Usage: python scripts/build_predictions.py <export.xlsx>
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "predictions.json"
JST = dt.timezone(dt.timedelta(hours=9))
RESULTS = {"成功", "失敗", "延期"}


def num(value):
    """Return a float, or None for blanks, error cells and text."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace("−", "-").replace("％", "%")
    if not text or text.startswith("#"):
        return None
    try:
        if text.endswith("%"):
            return float(text[:-1]) / 100
        return float(text)
    except ValueError:
        return None


def day(value):
    if isinstance(value, dt.datetime):
        return value.date().isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    return None


def text(value):
    if value is None:
        return None
    s = str(value).strip()
    return None if not s or s.startswith("#") else s


def rounded(value, digits=4):
    return None if value is None else round(value, digits)


def build(path: Path) -> dict:
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    rows = [r for r in wb["候補"].iter_rows(values_only=True) if r and r[0]]
    header = rows[0]
    items = []
    latest = None
    for raw in rows[1:]:
        row = dict(zip(header, raw))
        cid = text(row.get("候補ID"))
        ticker = text(row.get("ティッカー"))
        if not cid or not ticker or cid.upper().startswith("TEST") or ticker.upper() == "TEST":
            continue
        updated = row.get("最終更新")
        if isinstance(updated, dt.datetime) and (latest is None or updated > latest):
            latest = updated
        fmt = "percent" if text(row.get("予想の形式（株価／%）")) == "%" else "price"
        base = num(row.get("予想の基準株価（ドル）"))
        prediction = {
            "format": fmt,
            "probability": rounded(num(row.get("推定成功確率")), 3),
            "basePrice": rounded(base),
            "baseDate": day(row.get("予想の基準日")),
            "success": {
                "pct": rounded(num(row.get("成功時の変動"))),
                "low": rounded(num(row.get("成功時の幅（下限）"))),
                "high": rounded(num(row.get("成功時の幅（上限）"))),
            },
            "failure": {
                "pct": rounded(num(row.get("失敗時の変動"))),
                "high": rounded(num(row.get("失敗時の幅（小さい下げ）"))),
                "low": rounded(num(row.get("失敗時の幅（大きい下げ）"))),
            },
        }
        if fmt == "price":
            prediction["success"].update(
                price=rounded(num(row.get("成功時の予想株価（ドル）"))),
                priceLow=rounded(num(row.get("成功時の株価の幅（下限）"))),
                priceHigh=rounded(num(row.get("成功時の株価の幅（上限）"))),
            )
            prediction["failure"].update(
                price=rounded(num(row.get("失敗時の予想株価（ドル）"))),
                priceHigh=rounded(num(row.get("失敗時の株価の幅（高い側）"))),
                priceLow=rounded(num(row.get("失敗時の株価の幅（低い側）"))),
            )
        result = text(row.get("結果"))
        outcome = None
        if result in RESULTS:
            hit = text(row.get("予想株価の幅に入ったか（自動）")) or text(row.get("予測の幅に入ったか"))
            outcome = {
                "result": result,
                "announcedOn": day(row.get("実際の発表日")),
                "closeBefore": rounded(num(row.get("発表前の最後の終値（ドル）"))),
                "closeAfter": rounded(num(row.get("翌営業日の終値（ドル）"))),
                "move": rounded(num(row.get("実際の変動"))),
                "inRange": {"入った": True, "外れた": False}.get(hit) if result != "延期" else None,
            }
        items.append({
            "id": cid,
            "ticker": ticker,
            "company": text(row.get("会社名")),
            "sector": text(row.get("分野")),
            "eventType": text(row.get("材料の種類")),
            "eventDate": day(row.get("材料日")),
            "dateConfidence": text(row.get("日付確度")),
            "prediction": prediction,
            "outcome": outcome,
        })
    items.sort(key=lambda x: (x["eventDate"] or "9999", x["ticker"]))
    return {
        "generatedAt": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "sheetUpdatedAt": latest.replace(tzinfo=JST).isoformat() if latest else None,
        "items": items,
    }


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    payload = build(Path(sys.argv[1]))
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    done = sum(1 for i in payload["items"] if i["outcome"])
    print(f"wrote {OUT.relative_to(ROOT)}: {len(payload['items'])} items, {done} with results")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
