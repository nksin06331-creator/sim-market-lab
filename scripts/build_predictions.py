#!/usr/bin/env python3
"""Build the public prediction board from the private prediction sheet.

Only prediction outputs and their outcomes are published. Everything that shows
how a prediction is made (scores, reasoning, conditions, implied volatility,
option plans, SNS signals, budgets, holdings, sources, review notes) is left out.

Usage:
  python scripts/build_predictions.py <export.xlsx>   # from a manual xlsx export
  python scripts/build_predictions.py --sheets        # from the Google Sheets API

--sheets reads two environment variables (set as GitHub Actions secrets):
  GOOGLE_SERVICE_ACCOUNT_JSON  service-account key JSON with read access to the sheet
  PREDICTION_SHEET_ID          the spreadsheet id
"""
from __future__ import annotations

import base64
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "predictions.json"
JST = dt.timezone(dt.timedelta(hours=9))
RESULTS = {"成功", "失敗", "延期"}
TAB = "候補"
DATE_COLUMNS = {"最終更新", "材料日", "予想の基準日", "実際の発表日"}
SHEETS_EPOCH = dt.datetime(1899, 12, 30)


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


def read_xlsx(path: Path) -> list[tuple]:
    import openpyxl  # only needed for manual exports

    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    return list(wb[TAB].iter_rows(values_only=True))


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _access_token(key: dict) -> str:
    """Exchange a service-account key for a read-only token (RS256 via openssl)."""
    now = int(time.time())
    header = _b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    claims = _b64(json.dumps({
        "iss": key["client_email"],
        "scope": "https://www.googleapis.com/auth/spreadsheets.readonly",
        "aud": key.get("token_uri", "https://oauth2.googleapis.com/token"),
        "iat": now,
        "exp": now + 600,
    }).encode())
    unsigned = f"{header}.{claims}".encode()
    with tempfile.NamedTemporaryFile("w", suffix=".pem") as pem:
        pem.write(key["private_key"])
        pem.flush()
        signature = subprocess.run(
            ["openssl", "dgst", "-sha256", "-sign", pem.name],
            input=unsigned, capture_output=True, check=True,
        ).stdout
    assertion = f"{unsigned.decode()}.{_b64(signature)}"
    body = urllib.parse.urlencode({
        "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
        "assertion": assertion,
    }).encode()
    req = urllib.request.Request(key.get("token_uri", "https://oauth2.googleapis.com/token"), data=body)
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)["access_token"]


def read_sheets(sheet_id: str, key: dict) -> list[tuple]:
    token = _access_token(key)
    rng = urllib.parse.quote(f"{TAB}!A1:CZ1000")
    url = (f"https://sheets.googleapis.com/v4/spreadsheets/{urllib.parse.quote(sheet_id)}/values/{rng}"
           "?valueRenderOption=UNFORMATTED_VALUE&dateTimeRenderOption=SERIAL_NUMBER")
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=30) as res:
        values = json.load(res).get("values", [])
    if not values:
        return []
    header = values[0]
    rows = [tuple(header)]
    date_idx = {i for i, name in enumerate(header) if name in DATE_COLUMNS}
    for raw in values[1:]:
        raw = list(raw) + [None] * (len(header) - len(raw))
        for i in date_idx:
            if isinstance(raw[i], (int, float)) and not isinstance(raw[i], bool):
                raw[i] = SHEETS_EPOCH + dt.timedelta(days=raw[i])
        rows.append(tuple(raw))
    return rows


def build(rows: list[tuple]) -> dict:
    rows = [r for r in rows if r and r[0]]
    if not rows:
        raise ValueError(f"{TAB} tab is empty")
    header = rows[0]
    if "候補ID" not in header or "ティッカー" not in header:
        raise ValueError(f"{TAB} tab has an unexpected header")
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
    if sys.argv[1] == "--sheets":
        sheet_id = os.environ.get("PREDICTION_SHEET_ID", "").strip()
        key_json = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
        if not sheet_id or not key_json:
            # Fail loudly: a silent skip made every scheduled run look successful
            # while the board never updated.
            print("::error::PREDICTION_SHEET_ID / GOOGLE_SERVICE_ACCOUNT_JSON are not set "
                  "(Settings > Secrets and variables > Actions)")
            return 1
        rows = read_sheets(sheet_id, json.loads(key_json))
    else:
        rows = read_xlsx(Path(sys.argv[1]))
    payload = build(rows)
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("items") == payload["items"] and old.get("sheetUpdatedAt") == payload["sheetUpdatedAt"]:
            print("no changes in the published predictions")
            return 0
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    done = sum(1 for i in payload["items"] if i["outcome"])
    print(f"wrote {OUT.relative_to(ROOT)}: {len(payload['items'])} items, {done} with results")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
