"""Show catalyst outcomes as event-adjusted prices from the current price.

v6.2 rule 05 §6: PostEventPrice = (M0 + ΔEquity_outcome) / shares, with
M0 = current price × current diluted shares. The report generators compute a
conditional 2027 value X for each outcome with the shared scenario model. The
equity change of that outcome against the standard case is

    ΔEquity = (X − standard case price) × standard case future diluted shares

so the event-adjusted price is P0 + ΔEquity / current diluted shares.

The script also adds the separate "発表直後の値動き目安" (rule 05 §7 D) from
data/event-reactions.json to every catalyst card. It is idempotent: bundles that
were already converted are left as they are. Run it after regenerating a report
and before scripts/apply_report_ui.py. It does not change signals.
"""
from __future__ import annotations

import argparse
import copy
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARK = "今の株価起点のイベント後株価（05 §6）"
OLD_NOTE_DROP = ("良い結果でも基準株価より低い試算となり得る。",)
BENCH_NAME = {"^GSPC": "S&P500", "^N225": "日経平均"}


def money(value: float, currency: str) -> str:
    if currency == "JPY":
        return f"{value:,.0f}円"
    return f"${value:,.2f}"


def signed_money(value: float, currency: str) -> str:
    sign = "+" if value >= 0 else "-"
    return sign + money(abs(value), currency)


def pct(value: float) -> str:
    return f"{value:+.1f}%"


def direction(low: float, high: float) -> str:
    if low >= 0 and high > 0:
        return "UP"
    if high <= 0 and low < 0:
        return "DOWN"
    return "FLAT" if max(abs(low), abs(high)) <= 5 else "MIXED"


def convert_bundle(bundle: dict) -> list[dict] | None:
    """Convert quantifiable outcomes in place. Returns per-outcome display data."""
    meta, cases, cap = bundle["meta"], bundle["scenario"]["cases"], bundle["capital_structure"]
    p0, base, future, current = meta["price"], cases[1]["price"], cases[1]["diluted_shares"], cap["diluted_shares"]
    currency = meta.get("currency", "USD")
    outcomes = [o for c in bundle["catalyst_report"]["catalysts"] for o in c["outcomes"] if o.get("quantifiable")]
    if any(o["method_note"].startswith(MARK) for o in outcomes):
        return None
    shown = []
    for catalyst in bundle["catalyst_report"]["catalysts"]:
        rows = []
        for outcome in catalyst["outcomes"]:
            if not outcome.get("quantifiable"):
                rows.append(None)
                continue
            old = list(outcome["price_range"])
            deltas = [(x - base) * future / current for x in old]
            prices = sorted(p0 + d for d in deltas)
            changes = [(x / p0 - 1) * 100 for x in prices]
            note = outcome["method_note"]
            for text in OLD_NOTE_DROP:
                note = note.replace(text, "")
            outcome["method_note"] = (
                f"{MARK}：今の株価{money(p0, currency)}に、当方モデルの条件付き価値"
                f"{money(old[0], currency)}〜{money(old[1], currency)}と標準シナリオ{money(base, currency)}の差を、"
                f"将来株式{future:,.0f}株から現在株式{current:,.0f}株へ換算して加算"
                f"（1株あたり{signed_money(min(deltas), currency)}〜{signed_money(max(deltas), currency)}）。"
                "評価倍率は変えないため、発表直後の実際の値動きより小さく出やすい。条件付き価値の計算入力："
                + note
            )
            outcome["price_range"] = prices
            outcome["price_change_pct_range"] = changes
            outcome["direction"] = direction(*changes)
            for attempt in outcome["quantification_attempts"]:
                if attempt["method"] == "CONDITIONAL_SCENARIO" and attempt["status"] == "USED":
                    attempt["reason"] = (
                        "結果別の条件付き価値と標準シナリオ価値の差を株主価値の増減とみなし、今の時価総額に加えて"
                        "イベント後株価を出す（05 §6）。他の標準入力は固定。"
                    )
            rows.append({"old": old, "prices": prices, "changes": changes, "deltas": sorted(deltas)})
        shown.append(rows)
    return shown


def reaction_for(stock_id: str, catalyst: dict, reactions: dict) -> dict:
    item = reactions["stocks"].get(stock_id)
    if catalyst["category"] != "EARNINGS":
        return {"status": "NOT_APPLICABLE", "reason": "決算のような定期イベントではなく、比べられる過去の同種の発表日を特定できないため。"}
    if not item or item["status"] != "AVAILABLE":
        count = item["event_count"] if item else 0
        return {"status": "INSUFFICIENT", "reason": f"確認できた過去の決算発表日が{count}回で、目安に必要な{reactions['minimum_events']}回に届かないため。"}
    return {"status": "AVAILABLE", **item}


def update_event_study_attempts(catalyst: dict, reaction: dict) -> None:
    for outcome in catalyst["outcomes"]:
        for attempt in outcome["quantification_attempts"]:
            if attempt["method"] != "SAME_COMPANY_EVENT_STUDY":
                continue
            if reaction["status"] == "AVAILABLE":
                attempt["status"] = "REJECTED"
                attempt["reason"] = (
                    f"過去{reaction['event_count']}回の決算発表の超過リターン（{pct(reaction['max_down_pct'])}〜"
                    f"{pct(reaction['max_up_pct'])}、大きさの中央値{reaction['median_abs_pct']:.1f}%）は"
                    "『発表直後の値動き目安』として別表示する。時間軸と前提が異なるため価格幅には使わない。"
                )
            else:
                attempt["status"] = "NOT_APPLICABLE"
                attempt["reason"] = reaction["reason"]


def reaction_html(reaction: dict, reactions: dict) -> str:
    title = "<b>発表直後の値動き目安（過去の実績）</b>"
    if reaction["status"] != "AVAILABLE":
        return f'<div class="reaction-guide is-empty">{title}<p>目安なし：{html.escape(reaction["reason"])}</p></div>'
    bench = BENCH_NAME.get(reaction["benchmark"], reaction["benchmark"])
    dates = "、".join(e["announcement_date"] for e in reaction["events"])
    return (
        f'<div class="reaction-guide">{title}'
        f'<p class="reaction-range">{pct(reaction["max_down_pct"])}〜{pct(reaction["max_up_pct"])}</p>'
        f'<p>過去{reaction["event_count"]}回の決算発表で、発表をはさむ2営業日の株価の動き（{bench}との差）。'
        f'上昇{reaction["up_count"]}回・下落{reaction["down_count"]}回、動きの大きさの中央値は{reaction["median_abs_pct"]:.1f}%。</p>'
        '<p class="reaction-note">過去の値動きで、次回の予測ではありません。上のイベント後株価とは別の計算で、合算しません。'
        f'対象日：{dates}。出典：{html.escape(reaction["source"])}、株価はYahoo Finance日足。</p></div>'
    )


def matching_div_end(text: str, start: int) -> int:
    depth = 0
    for match in re.compile(r"<div\b|</div>").finditer(text, start):
        depth += 1 if match.group(0) == "<div" else -1
        if depth == 0:
            return match.end()
    raise ValueError("unbalanced div")


HEADLINE_FIXES = {
    "良い結果でも基準価格以下の試算となり得ます。価格幅は2027年末の条件付き評価で、発表直後の反応予測ではありません。":
        "各結果の価格は、今の株価を出発点にしたイベント後株価の目安です。発表直後の実際の値動きは、各材料の「発表直後の値動き目安」を参照してください。",
    "基準価格との差は短期反応の予測ではなく、当方の条件付き価値との比較。":
        "価格は今の株価に、当方の条件付き価値と標準シナリオの差を加えたイベント後株価。短期反応の予測ではない。",
    "。。良い結果でも基準株価より低い試算となり得る。":
        "。上のイベント後株価は、この条件付き価値と標準シナリオの差を今の株価に加えたもの。",
}


def sync_attempt_text(segment: str, before: dict, after: dict) -> str:
    """Replace the old method-review reasons shown in a catalyst card."""
    for old_outcome, new_outcome in zip(before["outcomes"], after["outcomes"]):
        for old, new in zip(old_outcome["quantification_attempts"], new_outcome["quantification_attempts"]):
            if old["reason"] != new["reason"]:
                segment = segment.replace(html.escape(old["reason"], quote=False), html.escape(new["reason"], quote=False))
    # Generators label the method status in different words; the event study is shown separately.
    return re.sub(r"(同社[^：<]{0,6}：)(?:不採用・適用外|適用外)。(過去\d+回の決算発表の超過リターン)", r"\1不採用。\2", segment)


def patch_html(text: str, bundle: dict, shown: list, reactions_by_catalyst: list, reactions: dict, original: dict) -> str:
    meta, cases = bundle["meta"], bundle["scenario"]["cases"]
    currency, p0, base = meta.get("currency", "USD"), meta["price"], cases[1]["price"]
    cursor = 0
    for catalyst, rows, reaction in zip(bundle["catalyst_report"]["catalysts"], shown, reactions_by_catalyst):
        title_at = text.find(html.escape(catalyst["title"], quote=False), cursor)
        if title_at < 0:
            title_at = text.find(catalyst["title"], cursor)
        if title_at < 0:
            raise ValueError(f"catalyst title not found: {catalyst['title']}")
        start = text.find('<div class="outcomes">', title_at)
        end = matching_div_end(text, start)
        block = text[start:end]
        pieces = block.split('<div class="outcome">')
        for index, row in enumerate(rows, start=1):
            if row is None:
                continue
            piece = pieces[index]
            impact = re.search(r'<div class="impact">([^<]*)</div>\s*<p>[^<]*</p>', piece)
            if not impact:
                raise ValueError(f"impact block not found in {catalyst['id']}")
            sep = "〜" if "〜" in impact.group(1) else "～"
            new = (
                f'<div class="impact">{money(row["prices"][0], currency)}{sep}{money(row["prices"][1], currency)}</div>'
                f'<p>今の株価比 {pct(row["changes"][0])}{sep}{pct(row["changes"][1])}</p>'
                f'<p class="model-basis">モデル上の条件付き価値{money(row["old"][0], currency)}{sep}{money(row["old"][1], currency)}と'
                f'標準シナリオ{money(base, currency)}の差（1株{signed_money(row["deltas"][0], currency)}{sep}{signed_money(row["deltas"][1], currency)}）を今の株価に加算。</p>'
            )
            pieces[index] = piece[:impact.start()] + new + piece[impact.end():]
        basis = (
            f'<p class="impact-basis">価格は今の株価{money(p0, currency)}を出発点に、各結果が当方の標準シナリオと比べて'
            '株主価値をどれだけ増減させるかを加えた「イベント後の株価」の目安です。評価倍率は変えていません。</p>'
        )
        new_block = basis + '<div class="outcome">'.join(pieces) + reaction_html(reaction, reactions)
        text = text[:start] + new_block + text[end:]
        cursor = start + len(new_block)
        nxt = len(text)
        index = bundle["catalyst_report"]["catalysts"].index(catalyst)
        if index + 1 < len(bundle["catalyst_report"]["catalysts"]):
            following = bundle["catalyst_report"]["catalysts"][index + 1]["title"]
            found = text.find(html.escape(following, quote=False), cursor)
            nxt = found if found >= 0 else nxt
        before = original["catalyst_report"]["catalysts"][index]
        segment = sync_attempt_text(text[title_at:nxt], before, catalyst)
        text = text[:title_at] + segment + text[nxt:]
        cursor += len(segment) - (nxt - title_at)
    for old, new in HEADLINE_FIXES.items():
        text = text.replace(old, new)
    return text


def run(stock_id: str, reactions: dict, dry_run: bool = False) -> bool:
    bundle_path = ROOT / f"data/reports/{stock_id}.json"
    html_path = ROOT / f"stocks/{stock_id}/catalysts.html"
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    original = copy.deepcopy(bundle)
    shown = convert_bundle(bundle)
    if shown is None:
        return False
    found = [reaction_for(stock_id, c, reactions) for c in bundle["catalyst_report"]["catalysts"]]
    for catalyst, reaction in zip(bundle["catalyst_report"]["catalysts"], found):
        update_event_study_attempts(catalyst, reaction)
    text = patch_html(html_path.read_text(encoding="utf-8"), bundle, shown, found, reactions, original)
    if not dry_run:
        bundle_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        html_path.write_text(text, encoding="utf-8")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="*", help="stock ids (default: every stock in data/stocks.json)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    reactions = json.loads((ROOT / "data/event-reactions.json").read_text(encoding="utf-8"))
    ids = args.ids or [s["id"] for s in json.loads((ROOT / "data/stocks.json").read_text(encoding="utf-8"))["stocks"]]
    for stock_id in ids:
        if not (ROOT / f"data/reports/{stock_id}.json").exists():
            continue
        print(stock_id, "converted" if run(stock_id, reactions, args.dry_run) else "already converted")


if __name__ == "__main__":
    main()
