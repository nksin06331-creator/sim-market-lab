"""Refresh every published stock report for 2026-12-22.

Each stock keeps its own report family's generator or renderer; this driver adds
the news since the previous analysis date, moves the base price to the latest
close (see refresh_20261222_common.CLOSES), recomputes the signal and redraws the
three pages. Planet Labs is refreshed by generate_planet_labs_reports.py.

    python scripts/refresh_20261222.py [stock-id ...]
    python scripts/rebase_catalyst_impacts.py
    python scripts/apply_report_ui.py

No network access: every new fact below was checked against the listed sources
on 2026-12-22.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import refresh_20261222_common as common
from refresh_20261222_common import (DATE, add_source, load_bundle, make_signal, publish_signal, reprice,
                                     save_bundle, set_claim, unconvert)

ROOT = Path(__file__).resolve().parents[1]
STATS = json.loads((ROOT / "data/report-inputs/quote-stats-20261222.json").read_text(encoding="utf-8"))


def quote_stats(stock_id: str, unit: str) -> str:
    s = STATS[stock_id]
    return (f"52週高値{s['high52']:,}{unit}、安値{s['low52']:,}{unit}（{s['last']}までの日足）。20営業日の株価リターン{s['ret20']:+.1f}%。"
            "これらは参考情報で、総合判定には使わない。")


def usd_quote(stock_id: str) -> str:
    price, asof = common.CLOSES[stock_id]
    return f"評価基準株価{price:,.2f}USD（2026年12月21日の米国終値、{asof}）。"


def yen_quote(stock_id: str) -> str:
    price, asof = common.CLOSES[stock_id]
    return f"評価基準株価{price:,.0f}円（2026年12月22日の東証終値、{asof}）。"


# ---------------------------------------------------------------- Eli Lilly

def refresh_lly(materials: Path) -> dict:
    import generate_eli_lilly_reports as renderer

    sid = "eli-lilly-lly"
    b = load_bundle(sid)
    unconvert(b)
    reprice(b, sid)
    add_source(b, "S8", "FDA、Foundayoを2型糖尿病の治療薬として承認（会社発表）", "https://investor.lilly.com/node/55426",
               "2026-12-11", "Eli Lilly and Company", "IR", True)
    add_source(b, "S9", "Innovation Dayでのretatrutideの直接比較データと申請時期（Fierce Biotech）",
               "https://www.fiercebiotech.com/biotech/lilly-eyes-durable-growth-obesity-pipeline-builds-mammoth-wins",
               "2026-12-07", "Fierce Biotech")
    set_claim(b, "QUOTE", usd_quote(sid), source_ids=["S5"], confidence="HIGH")
    set_claim(b, "QUOTE_STATS", "LLYの" + quote_stats(sid, "USD"), source_ids=["S5"], confidence="HIGH")
    set_claim(b, "PRODUCT", "MounjaroとZepboundは同一成分tirzepatideのブランド。Foundayo（orforglipron）は経口GLP-1で、米国では2026年4月に肥満症、"
              "12月11日に2型糖尿病の治療薬として承認された。承認済みの適応は今後の未達成イベントに数えない。[S1,S2,S8]",
              source_ids=["S1", "S2", "S8"], confidence="HIGH")
    set_claim(b, "INNOVATION", "12月7日のInnovation Dayで、retatrutideは肥満症の直接比較試験（80週）で体重減少25.7%と、Zepboundの20.3%を上回ったと報じられた。"
              "吐き気・下痢などの副作用はZepboundより多い。会社は米国の承認申請を2027年1〜3月に予定。申請は承認を意味しない。",
              source_ids=["S7", "S9"])
    set_claim(b, "C2", "Retatrutideは開発中で未承認。肥満症・糖尿病の3相で主要評価項目を達成し、Zepboundとの直接比較でも上回った。"
              "米国申請は2027年1〜3月の会社予定で、審査期間と承認の可否は未確定。", source_ids=["S7", "S9", "S1"])
    set_claim(b, "REFRESH", "12月11日のFoundayo 2型糖尿病承認と、12月7日のInnovation Dayの内容を反映し、12月21日の米国終値で株価評価を更新した。"
              "2027年の利益・倍率・確率は前回と同じで、今回のニュースは標準シナリオの範囲内と判断した。", "MODEL_ESTIMATE",
              ["S8", "S9", "S5"], "MEDIUM", "rebase_price_only")
    cat = next(c for c in b["catalyst_report"]["catalysts"] if c["id"] == "C2")
    cat.update(title="retatrutideの米国申請と審査", category="REGULATORY", status="WINDOWED", importance=4,
               plain_language="次世代の肥満症薬retatrutideの米国申請（2027年1〜3月の会社予定）と、その後の審査。"
                              "Zepboundを上回る体重減少と、副作用の多さの両面が審査と処方の広がりを左右する。",
               leading_indicators=["申請の受理と審査期間", "副作用による中止率", "保険者の評価"],
               update_triggers=["申請受理・審査日程の公表", "安全性情報", "追加の3相データ"],
               source_ids=["S9", "S7", "S1"], claim_ids=["C2", "INNOVATION", "EVENT_MODEL"])
    cat["date"] = dict(display_text="2027年1〜3月に申請予定（会社予定）", start_date="2027-01-01", end_date="2027-03-31",
                       precision="QUARTER", basis="COMPANY_GUIDANCE", confidence="MEDIUM", timezone="America/New_York",
                       source_ids=["S9"])
    c1 = next(c for c in b["catalyst_report"]["catalysts"] if c["id"] == "C1")
    c1["plain_language"] = c1["plain_language"] + " 12月11日に2型糖尿病の承認も得て、Foundayoの対象患者が広がった。"
    c1["source_ids"] = sorted(set(c1["source_ids"]) | {"S8"})
    signal = make_signal(sid, b, 55.0, 45.0,
                         "2027年の利益×PERの条件付き評価。Foundayoの糖尿病承認とretatrutideの強い比較データは標準シナリオ内とみて前提は据え置き、"
                         "株価の下落で株価評価が下がった。会社の成功確率や売買推奨ではない。")
    v = signal["components"]["valuation"]
    set_claim(b, "SIGNAL", f"総合判定は株価評価{v}、カタリスト55、企業基盤リスク45の加重平均{signal['position']}。株価評価は12月21日終値を"
              "悲観〜標準の間の位置で換算。材料55はFoundayoの適応拡大とretatrutideの申請を、企業45は黒字・営業CFと主力薬集中・借入を根拠とする主観評価。",
              "MODEL_ESTIMATE", ["S1", "S2", "S5", "S8", "S9"], "MEDIUM", "signal_methodology_v1")
    save_bundle(sid, b)
    renderer.BUNDLE = common.bundle_path(sid)
    renderer.build(materials)
    publish_signal(sid, signal)
    return signal


# ---------------------------------------------------------------- CoreWeave

CRWV_NET_RAISE = 2.96e9        # $3.0B gross: 7M shares + 43M pre-funded warrants at $60, net of costs
CRWV_NEW_SHARES = 50e6          # pre-funded warrants are nearly free to exercise, so they count as shares
CRWV_ATM_NET, CRWV_ATM_SHARES = 1.715e9, 35e6   # the earlier ATM assumption this raise replaces
CRWV_WARRANTS, CRWV_WARRANT_STRIKE = 50e6, 95.0


def refresh_crwv(materials: Path) -> dict:
    import generate_coreweave_reports as renderer

    sid = "coreweave-crwv"
    b = load_bundle(sid)
    unconvert(b)
    cap, cases = b["capital_structure"], b["scenario"]["cases"]
    base_shares_old = cases[1]["diluted_shares"]
    d_cash, d_shares = CRWV_NET_RAISE - CRWV_ATM_NET, CRWV_NEW_SHARES - CRWV_ATM_SHARES

    def shift(x: float, shares_old: float) -> float:
        """Same equity bridge with the actual raise in place of the assumed ATM."""
        return (x * shares_old + d_cash) / (shares_old + d_shares)

    for case in cases:
        old_shares = case["diluted_shares"]
        case["equity_value"] += d_cash
        case["diluted_shares"] = old_shares + d_shares
        notes = [n.replace("ATM純調達1.715十億USD", "12月の株式発行の純調達2.96十億USD（5,000万株相当、前回のATM仮定17.15億ドル・3,500万株を置き換え）")
                 for n in case["conditions"]]
        if case["label"] == "BULL":
            case["equity_value"] += CRWV_WARRANTS * CRWV_WARRANT_STRIKE
            case["diluted_shares"] += CRWV_WARRANTS
            notes.append("1株価値が行使価格95ドルを上回るため、12月に発行したワラント5,000万株の行使（現金47.5億ドル）を加える。")
        case["conditions"] = notes
        case["price"] = case["equity_value"] / case["diluted_shares"]
    for catalyst in b["catalyst_report"]["catalysts"]:
        for outcome in catalyst["outcomes"]:
            if outcome.get("quantifiable"):
                outcome["price_range"] = [shift(v, base_shares_old) for v in outcome["price_range"]]
                outcome["method_note"] += " 12月の株式発行（純調達29.6億ドル・5,000万株相当）を前回のATM仮定と置き換えて再計算。"
    for item in b["scenario"]["sensitivity"]:
        item["result_prices"] = [shift(v, base_shares_old) for v in item["result_prices"]]
    report = b["catalyst_report"]
    report["overall_priced_in"]["all_events_excluded_equity_value"] += d_cash
    for catalyst in report["catalysts"]:
        priced = catalyst["priced_in"]
        if priced.get("quantifiable") and priced.get("event_excluded_equity_value") is not None:
            priced["event_excluded_equity_value"] += d_cash
    cap["cash"] += CRWV_NET_RAISE
    cap["diluted_shares"] += CRWV_NEW_SHARES
    monthly_burn = (cap["ttm_capex"] - cap["ttm_operating_cash_flow"]) / 12
    cap["runway_months"] = (cap["cash"] - cap["restricted_cash"] - cap["minimum_operating_cash"]) / monthly_burn
    cap["dilution_notes"] = list(cap.get("dilution_notes", [])) + [
        "12月7日に株式700万株とプレファンド・ワラント4,300万株を1株60ドルで発行（純調達約29.6億ドル）。9月末の現金と株式数に加えたプロフォーマ値。",
        "同時に発行した行使価格95ドル・5年のワラント5,000万株は、1株価値が95ドルを超える楽観ケースだけ行使を見込む。"]
    reprice(b, sid)
    add_source(b, "S8", "30億ドルの株式・ワラント発行の価格決定（会社発表の転載）", "https://www.webull.com/news/16052629459043328",
               "2026-12-07", "CoreWeave, Inc.", "IR", True)
    add_source(b, "S9", "株式とプレファンド・ワラント30億ドルの案件概要（Davis Polk）",
               "https://www.davispolk.com/experience/coreweave-3-billion-stock-and-pre-funded-warrants", "2026-12-09", "Davis Polk")
    add_source(b, "S10", "株式発行と43億ドルの遅延実行型タームローンで計95億ドル超を調達（Pulse 2.0）",
               "https://pulse2.com/coreweave-announces-more-than-9-5-billion-in-financing-to-fund-backlog-through-2027/", "2026-12-08", "Pulse 2.0")
    set_claim(b, "OFFERING", "12月7日、Jane Streetに株式700万株とプレファンド・ワラント4,300万株を1株60ドル（12月4日終値の25%増し）で発行し、"
              "純調達は約29.6億ドル。同時に行使価格95ドル・期間5年のワラント5,000万株も発行した。会社は43億ドルの遅延実行型タームローンと合わせ、"
              "2027年までの受注残の設備資金として計95億ドル超を確保したと説明。", source_ids=["S8", "S9", "S10"], confidence="HIGH")
    set_claim(b, "SHARES", "10月30日時点A株465,847,732＋B株90,277,992＝556,125,724株。9月末のEPSから除外されたオプション2300万、RSU等3100万、ワラント400万に、"
              "12月の株式・プレファンド・ワラント5,000万株を加え、評価用株式664,125,724株と推定。行使価格95ドルのワラント5,000万株は"
              "1株価値が95ドルを超えるときだけ加える。転換社債100百万株は別扱い。", "MODEL_ESTIMATE", ["S2", "S8"], "MEDIUM")
    set_claim(b, "CAPITAL", "9月末現金・同等物41.22億ドル、制限現金22.82億ドルに、12月の株式発行の純調達約29.6億ドルを加えたプロフォーマ現金は93.64億ドル。"
              "借入元本475.05億ドルとファイナンスリース6.49億ドルを合わせた評価用負債は481.54億ドル。43億ドルの遅延実行型タームローンは"
              "引き出すまで負債にも現金にも加えない。営業リース186.97億ドルは利益への接続と整合させ、EVから二重控除しない。",
              "MODEL_ESTIMATE", ["S2", "S8", "S10"], "MEDIUM")
    set_claim(b, "FUTURE_FINANCE", "9月末から2027年末までの仮定。純新規借入100／200／250億ドル（43億ドルのタームローンを含む）、期末自由現金30／50／70億ドル。"
              "前回置いたATM3500万株（純調達17.15億ドル）は、12月に実際に行った株式発行5,000万株（純調達29.6億ドル）に置き換えた。"
              "既存評価用株式に将来報酬等1000万／2000万／3000万株を加える。追加の公募は置かない。", "MODEL_ESTIMATE", ["S2", "S8"], "LOW")
    set_claim(b, "RUNWAY", f"TTM営業CF71.97億ドル、現金設備投資276.18億ドル。プロフォーマ総現金93.64−制限現金22.82−仮定最低運転資金20＝使用可能50.82億ドル。"
              f"過去投資ペースによる簡易ランウェイ約{cap['runway_months']:.1f}か月。これは資金枯渇日予測ではない。将来前受金・タームローン・借換えを含まないため、"
              "各シナリオで資金調達を条件化。", "MODEL_ESTIMATE", ["S1", "S2", "S8"], "LOW")
    set_claim(b, "QUOTE", usd_quote(sid), source_ids=["S5"], confidence="HIGH")
    set_claim(b, "QUOTE_STATS", "CRWVの" + quote_stats(sid, "ドル"), source_ids=["S5"], confidence="HIGH")
    set_claim(b, "REFRESH", "2026年12月22日、12月7日の株式・ワラント発行と、43億ドルのタームローンを反映。前回のATM仮定を実際の発行に置き換え、"
              "楽観ケースだけ95ドルのワラント行使を加えた。売上・倍率・確率は前回と同じ。基準株価は12月21日の米国終値。",
              "MODEL_ESTIMATE", ["S8", "S9", "S10", "S5"], "MEDIUM", "rebase_price_and_equity_raise")
    signal = make_signal(sid, b, 60.0, 80.0,
                         "2027年売上×倍率の条件付き評価。12月の株式発行と借入枠で2027年までの設備資金の見通しが立った一方、5,000万株の希薄化と"
                         "95ドルのワラントが加わった。重債務・顧客集中は残る。会社の成功確率や売買推奨ではない。")
    v = signal["components"]["valuation"]
    set_claim(b, "SIGNAL", f"株価評価{v}、カタリスト60、企業基盤リスク80の加重平均{signal['position']}。株価評価は12月21日終値の悲観〜標準の位置を線形換算"
              "（前回の資金負担による上乗せは、資金確保を受けて外した）。資金調達の材料が一部片付いたため材料を65→60、2027年までの資金の見通しで"
              "企業を85→80へ下げた。日々の価格から自動生成しない。", "MODEL_ESTIMATE", ["S1", "S2", "S5", "S8"], "MEDIUM", "signal_methodology_v1")
    c3 = next(c for c in b["catalyst_report"]["catalysts"] if c["id"] == "C3")
    c3["plain_language"] += " 12月に株式発行（純調達約29.6億ドル）と43億ドルのタームローンで計95億ドル超を確保した。残る焦点は前受金の受領と借換え。"
    c3["source_ids"] = sorted(set(c3["source_ids"]) | {"S8", "S10"})
    c3["claim_ids"] = sorted(set(c3["claim_ids"]) | {"OFFERING"})
    save_bundle(sid, b)
    renderer.build(materials)
    publish_signal(sid, signal)
    return signal


# ------------------------------------------------- Kioxia, Sumitomo Electric, Furukawa Electric

JP_ELECTRICAL = {
    # id: (catalysts, businessRisk, summary, refresh note)
    "kioxia-285a": (65, 65, "正常化利益×PERの条件付き評価。12月の最大2.2兆円・4億株の自社株買い枠は、取得株を米国ADSの売出しに使う予定で"
                     "株式数の減少が確定しないため、シナリオの株式数は据え置いた。メモリ市況と大規模投資の不確実性を総合。会社の成功確率や売買推奨ではない。",
                     "12月4日の自社株買い枠（上限4億株・2.2兆円、12月21日〜2027年3月31日の市場買付け）と、米国ADS上場の準備を反映。"),
    "sumitomo-electric-5802": (55, 40, "正常化利益×PERの条件付き評価。光製品の伸びと電力・自動車の利益、中計の還元を総合。前回から新しい会社開示はなく、"
                               "株価の変化だけを反映した。会社の成功確率や売買推奨ではない。",
                               "11月27日以降に新しい決算・会社予想の開示はなく、株価の変化だけを反映した。"),
    "furukawa-electric-5801": (60, 55, "正常化利益×PERの条件付き評価。データセンター向け光製品の収益化と供給能力、電力・自動車と銅価格を総合。"
                               "前回から新しい会社開示はなく、株価の変化だけを反映した。会社の成功確率や売買推奨ではない。",
                               "11月27日以降に新しい決算・会社予想の開示はなく、株価の変化だけを反映した。12月上旬の株価上昇は他社のデータセンター投資の報道によるもので、"
                               "会社の開示ではない。"),
}


def refresh_jp_electrical(materials: Path, sid: str) -> dict:
    import generate_jp_electrical_20261127 as renderer

    catalysts, risk, summary, note = JP_ELECTRICAL[sid]
    b = load_bundle(sid)
    unconvert(b)
    reprice(b, sid)
    s = STATS[sid]
    set_claim(b, "QUOTE", yen_quote(sid) + f"52週高値{s['high52']:,}円・安値{s['low52']:,}円。株価と全モデルを分割後に統一。",
              source_ids=["SQ"], confidence="HIGH")
    set_claim(b, "QUOTE_STATS", f"直近20営業日の株価リターン{s['ret20']:+.1f}%（{s['last']}までの日足）。配当調整・リスク調整なし。総合判定には使わない。",
              source_ids=["SQ"], confidence="HIGH")
    if sid == "kioxia-285a":
        add_source(b, "S3", "自己株式の取得枠設定（上限4億株・2.2兆円）の報道（みんかぶ）", "https://s.minkabu.jp/news/4679337",
                   "2026-12-07", "みんかぶ")
        add_source(b, "S4", "大規模な自社株買いと米国ADS上場の準備（FourWeekMBA）", "https://fourweekmba.com/?p=341748", "2026-12-05", "FourWeekMBA")
        set_claim(b, "BUYBACK", "12月4日、取得株数の上限4億株（11月30日時点の発行済株式〔自己株式を除く〕の25.0%）、取得総額の上限2.2兆円の自己株式取得枠を決議。"
                  "期間は12月21日〜2027年3月31日で、東京証券取引所の市場買付け。取得株の全部または一部は、準備中の米国預託株式（ADS）の売出しに充てる予定と報じられた。"
                  "上限は枠であり、実際の取得額・株数ではない。", source_ids=["S3", "S4"], confidence="MEDIUM")
        set_claim(b, "C3", "自社株取得・借入返済と配当方針、訴訟引当金、大株主売却による需給を確認。12月に上限4億株・2.2兆円の自社株買い枠を設定し、"
                  "取得株は米国ADSの売出しに使う予定。株式数が減るか、米国の新しい株主へ移るだけかで1株価値への影響が変わる。"
                  "分割後相当30円の中間配当は12月8日に効力発生。", source_ids=["S1", "S2", "S3", "S4"])
        cat = next(c for c in b["catalyst_report"]["catalysts"] if c["id"] == "C3")
        cat["plain_language"] += " 12月に上限4億株・2.2兆円の自社株買い枠を設定（12月21日〜3月31日）。取得株は米国ADSの売出しに使う予定で、株式数への最終的な影響は未確定。"
        cat["source_ids"] = sorted(set(cat["source_ids"]) | {"S3", "S4"})
        cat["claim_ids"] = sorted(set(cat["claim_ids"]) | {"BUYBACK"})
        b["capital_structure"]["dilution_notes"].append(
            "12月の自社株買い枠（上限4億株）は、取得株を米国ADSの売出しに使う予定のため、将来株式数から差し引いていない。消却が決まれば再計算する。")
    signal = make_signal(sid, b, catalysts, risk, summary)
    v = signal["components"]["valuation"]
    set_claim(b, "SIGNAL", f"総合判定{signal['position']}・{signal['zone']}。株価評価{v}は分析時点の正常化利益モデルで悲観0・標準50・楽観100へ区分補間。"
              f"材料{catalysts}は各3材料の実現性と期待負担、企業基盤{risk}は収益分散・財務・市況/投資リスクの主観評価。{note}"
              "日々の株価更新で総合判定を変えない。", "MODEL_ESTIMATE", ["S1", "SQ"], "MEDIUM", "signal_methodology_v1")
    save_bundle(sid, b)
    renderer.build(sid, materials)
    publish_signal(sid, signal)
    return signal


# ---------------------------------------------------------------- AbCellera, MoonLake

def refresh_biopharma(materials: Path, sid: str) -> dict:
    import refresh_biopharma_20261127 as renderer

    b = load_bundle(sid)
    reprice(b, sid)  # the renderer recomputes the outcome model values itself
    s = STATS[sid]
    set_claim(b, "QUOTE", usd_quote(sid), source_ids=["S3"], confidence="HIGH")
    set_claim(b, "QUOTE_STATS", f"52週高値{s['high52']}・安値{s['low52']}USD。20営業日価格リターン{s['ret20']:+.1f}%（{s['last']}までの日足）。"
              "価格指標を総合判定や成功確率へ使わない。", source_ids=["S3"], confidence="HIGH")
    if sid == "moonlake-mltx":
        add_source(b, "S4", "HSのBLAのPDUFA目標日と米国の販売体制、PPPの3相試験開始（会社発表の転載）",
                   "https://finviz.com/news/433590/moonlake-announces-the-pdufa-goal-date-for-its-biologics-license-application-for-sonelokimab-in-hidradenitis-suppurativa-and-advances-its-us-commercial-build-and-a-new-phase-3-trial-in-palmoplantar-pustulosis",
                   "2026-12-15", "MoonLake Immunotherapeutics", "IR", True)
        add_source(b, "S5", "FDAがsonelokimabのHS審査期限を設定（Dermatology Times）",
                   "https://www.dermatologytimes.com/view/sonelokimab-hidradenitis-suppurativa-fda-sets-pdufa-date", "2026-12-15", "Dermatology Times")
        set_claim(b, "PRODUCT", "HS（化膿性汗腺炎）のBLAは9月30日に提出し、FDAが受理した。12月15日、会社はPDUFA目標日を2027年9月30日（標準審査、"
                  "諮問委員会の開催予定なし）と発表。対象は12歳以上の中等症〜重症HS。承認は未確定で、VELA-2の16週複合戦略は主要評価項目p=0.053だった。"
                  "掌蹠膿疱症（PPP）の3相試験NOVAで最初の患者に投与した。", source_ids=["S1", "S2", "S4", "S5"], confidence="HIGH")
        set_claim(b, "C1", "BLAは受理済みで、PDUFA目標日は2027年9月30日（標準審査、諮問委員会なし）。審査の結論・表示内容・承認の可否は未確定。",
                  source_ids=["S4", "S5"], confidence="HIGH")
        cat = b["catalyst_report"]["catalysts"][0]
        cat.update(title="HSの承認審査（PDUFA 2027年9月30日）", status="SCHEDULED",
                   plain_language="BLAは受理され、FDAの審査期限（PDUFA目標日）は2027年9月30日。標準審査で諮問委員会は予定されていない。"
                                  "承認されれば米国で最初のIL-17A/F阻害ナノボディのHS治療薬になるが、承認の可否と表示内容は未確定。",
                   source_ids=["S4", "S5", "S1"])
        cat["date"] = dict(display_text="2027年9月30日（PDUFA目標日・米国時間）", start_date="2027-09-30", end_date="2027-09-30",
                           precision="EXACT", basis="CONFIRMED", confidence="HIGH", timezone="America/New_York", source_ids=["S4", "S5"])
        catalysts, risk = 60.0, 80.0
        note = "BLA受理とPDUFA日の確定で審査日程の不確実性が一部解消したため材料を65→60へ。承認そのものは未確定。"
        summary = ("未承認資産のrNPVによる条件付き評価。HSのBLAが受理されPDUFA目標日（2027年9月30日）が決まった。承認・上市・資金の不確実性は残る。"
                   "会社の成功確率や売買推奨ではない。")
    else:
        add_source(b, "S5", "ABCL635の1/2相データをSABCS 2026で発表（会社発表）",
                   "https://www.biospace.com/press-releases/abcellera-announces-presentation-of-phase-1-2-data-for-abcl635-at-sabcs-2026",
                   "2026-12-03", "AbCellera Biologics", "IR", True)
        set_claim(b, "SABCS", "12月9日のサンアントニオ乳がんシンポジウム（SABCS）で、ABCL635の1/2相データ（服用初週の改善、65歳超の参加者）をポスター発表した。"
                  "既に公表済みの2相結果の追加解析で、後期開発の開始（2027年の会社予定）を確定させる情報ではない。", source_ids=["S5"])
        cat = b["catalyst_report"]["catalysts"][0]
        cat["source_ids"] = sorted(set(cat["source_ids"]) | {"S5"})
        cat["claim_ids"] = sorted(set(cat["claim_ids"]) | {"SABCS"})
        catalysts, risk = 75.0, 70.0
        note = "12月のSABCS発表は既存データの追加解析で、材料と企業の評価は据え置いた。"
        summary = ("開発資産のrNPVによる条件付き評価。株価は楽観ケースを上回り、ABCL635の後期開発への期待が強く入っている。"
                   "会社の成功確率や売買推奨ではない。")
    signal = make_signal(sid, b, catalysts, risk, summary)
    v = signal["components"]["valuation"]
    set_claim(b, "SIGNAL", f"3レポート総合判定{signal['position']}、{signal['zone']}。構成は株価評価{v}、カタリスト{catalysts}、企業基盤リスク{risk}。"
              f"株価評価は12月21日終値をシナリオ帯の位置で換算。{note}株価指標から自動生成しない。",
              "MODEL_ESTIMATE", ["S1", "S2", "S3"], "MEDIUM", "signal_methodology_v1")
    save_bundle(sid, b)
    renderer.build(sid, materials)
    publish_signal(sid, signal)
    return signal


# ---------------------------------------------------------------- ASPI, SEALSQ, Zeta (specialty builder)

def snapshot(sid: str) -> dict:
    """Yahoo Finance daily chart frozen at the refresh close (data/report-inputs/quotes-20261222)."""
    path = ROOT / "data/report-inputs/quotes-20261222" / f"{sid}.json"
    return json.loads(path.read_text(encoding="utf-8"))["chart"]["result"][0]


def set_fact(profile: dict, title: str, text: str) -> None:
    for fact in profile["facts"]:
        if fact[0] == title:
            fact[1] = text
            return
    profile["facts"].append([title, text])


def zeta_profile(p: dict) -> None:
    """Tealium acquisition (closed 2026-12-08), 2027 guidance and the $400M buyback."""
    p["cash"] = 340085000.0 - 175e6
    p["N"] = 278158456.4053801 + 10.2e6 + 1.2e6
    p["sources"] += [
        ["S3", "Tealium買収の完了と2026・2027年見通し（Form 8-K）", "https://www.sec.gov/Archives/edgar/data/0001851003/000119312526491004/zeta-ex99_1.htm", "2026-12-08", "FILING"],
        ["S4", "Tealium買収の合意（Form 8-K）", "https://www.sec.gov/Archives/edgar/data/0001851003/000119312526485185/zeta-ex99_1.htm", "2026-12-02", "FILING"],
        ["S5", "Tealium買収の対価内訳（PPC Land）", "https://ppc.land/zeta-global-acquires-tealium-for-175m-cash-and-10-2-million-new-shares/", "2026-12-08", "NEWS"],
        ["S6", "2027年見通しと市場予想との比較（Finimize）", "https://finimize.com/content/zeta-global-strikes-a-525-million-deal-for-tealium", "2026-12-02", "NEWS"],
    ]
    set_fact(p, "会社予想", "12月の会社見通しは2026年通期売上$1.863–1.867B（Tealium分$10Mを上乗せ）、GAAP EPS$0.22–0.24を維持。2027年は売上約$2.39B"
                       "（Tealium約$170Mを含む）、調整後EBITDA約$565M、調整後EPS$1.37。将来非GAAP値をGAAP純利益として扱わない。")
    set_fact(p, "財務", "9月末現金$340.085M、長期借入帳簿額$243.949M。12月のTealium買収で現金$175Mを支払い、評価用の現金は$165.085Mのプロフォーマ値。"
                     "評価では借入元本$250Mを控除。1～9月営業CF$210.260M、現金設備投資$10.862M。")
    set_fact(p, "株式数", "11月2日A・B合計255,458,977株。9月末RSU等14,445,635とオプション14,554,628（平均行使価格$13.84）を自己株方式で調整した約278.16M株に、"
                       "Tealium対価の約10.2M株と従業員向けPSU約1.2M株を加え、評価用株式は約289.56M株。")
    set_fact(p, "買収と希薄化", "12月2日にTealiumの買収で合意し、12月8日に完了。前払い$525Mは現金$175Mと株式約10.2M株（約$350M）。2029年までの売上・調整後EBITDA目標に応じ、"
                          "最大$200Mの株式による追加対価がある。10月にはSenso Agenticも買収。12月14日に2028年までの$400Mの自社株買い枠を承認した。")
    set_fact(p, "次の観測", "Tealiumの統合と顧客の重なり、Athena/AthenaOSの採用、2027年見通し（売上$2.39B）の達成度、追加対価と自社株買いの純株式数を追う。")
    p["finance_note"] = ("2027年末の借入元本を$250Mに固定。自由現金を$150M／$250M／$350M、将来希薄化株式を295M／300M／310M株と置く。Tealiumの現金対価$175Mを差し引いた"
                         "プロフォーマ現金から、営業CF・ソフトウェア投資・自社株買いの累積純増減を見込む。楽観ではTealiumの追加対価（株式最大$200M、約5M株）を加える。"
                         "自社株買い$400Mは株式報酬の希薄化を一部打ち消す前提で、全額の実行は仮定しない。")
    p["inputs"] = [
        dict(ev=2.15e9 * 0.22 * 14, cash=150e6, shares=295e6, prob=0.25,
             details="2027年売上$2.15B（会社見通し$2.39Bを下回る）、調整後EBITDA率22%、同倍率14倍。Tealium統合の遅れと広告予算の鈍化を仮定。"),
        dict(ev=565e6 * 17, cash=250e6, shares=300e6, prob=0.5,
             details="2027年売上$2.39B・調整後EBITDA$565M（会社見通し、Tealium含む）、同倍率17倍。会社見通しどおりに進む条件。"),
        dict(ev=2.6e9 * 0.26 * 20, cash=350e6, shares=310e6, prob=0.25,
             details="2027年売上$2.6B、調整後EBITDA率26%、同倍率20倍。Tealiumとの相乗効果とAthenaの採用が強く、追加対価も満額となる条件。"),
    ]
    p["model_note"] = ("2027年の当方仮定。標準は12月の会社見通し（売上$2.39B、調整後EBITDA$565M、Tealium含む）をそのまま使う。倍率14／17／20倍は同業中央値として確認した数値ではなく"
                       "感応度用の評価仮定。調整後EBITDAは株式報酬・償却等を除くため、株主利益や自由現金と同一視せず、将来株式数と現金収支を別に置く。")
    p["catalysts"][0][0] = "2027年見通しの達成と4Q業績"
    p["catalysts"][0][3] = "4Q決算と2027年の四半期業績／決算公表日は未確認"
    p["catalysts"][0][7:10] = ["Athenaの採用とTealiumの顧客拡大で、2027年売上・利益が会社見通しを上回る。",
                               "2027年見通し（売上$2.39B、調整後EBITDA$565M）に沿って進む。",
                               "広告予算・顧客利用が鈍化し、見通しを下回る。"]
    p["catalysts"][1][0] = "Tealium・Marigold・Sensoの統合とデータ・AI連携"
    p["catalysts"][1][7:10] = ["Tealiumの顧客データ基盤との連携が顧客拡大とCFに結びつき、追加対価の目標も達成する。",
                               "統合は進むが、短期利益は会社見通しの範囲。",
                               "統合費用・人材流出・製品連携の問題が生じる。"]
    p["catalysts"][2][0] = "営業CF・株式報酬と自社株買い"
    p["catalysts"][2][7:10] = ["現金転換率が高まり、$400Mの自社株買いで希薄化を上回る1株価値改善が進む。",
                               "会社FCF予想に概ね沿い、株式数も標準仮定の範囲。",
                               "調整後利益が増えてもCF転換が弱く、買収株式と報酬で株式数が増える。"]

    def m(rev, margin, mult, cash, shares, note):
        return dict(revenue=rev, margin=margin, multiple=mult, cash=cash, shares=shares, note=note)

    g = 565e6 / 2.39e9
    p["event_models"] = [
        [[m(2.5e9, .245, 17, 250e6, 300e6, "2027年売上$2.5B・EBITDA率24.5%・17倍"), m(2.6e9, .25, 17, 250e6, 300e6, "売上$2.6B・率25%・17倍")],
         [m(2.35e9, .23, 17, 250e6, 300e6, "売上$2.35B・率23%・17倍"), m(2.43e9, .24, 17, 250e6, 300e6, "売上$2.43B・率24%・17倍")],
         [m(2.15e9, .22, 15, 200e6, 300e6, "売上$2.15B・率22%・15倍、現金$200M"), m(2.25e9, .225, 16, 220e6, 300e6, "売上$2.25B・率22.5%・16倍")]],
        [[m(2.39e9, .25, 17, 240e6, 300e6, "統合でEBITDA率25%、追加統合支出$10M"), m(2.39e9, .26, 17, 230e6, 300e6, "率26%、追加支出$20M")],
         [m(2.39e9, .23, 17, 250e6, 300e6, "率23%、現金標準"), m(2.39e9, .24, 17, 245e6, 300e6, "率24%、追加支出$5M")],
         [m(2.39e9, .21, 16, 220e6, 300e6, "統合難航で率21%・16倍、追加支出$30M"), m(2.39e9, .22, 16, 230e6, 300e6, "率22%・16倍、追加支出$20M")]],
        [[m(2.39e9, g, 17, 350e6, 292e6, "自由現金$350M、自社株買いで株式292M"), m(2.39e9, g, 17, 400e6, 290e6, "自由現金$400M、株式290M")],
         [m(2.39e9, g, 17, 230e6, 300e6, "自由現金$230M、株式300M"), m(2.39e9, g, 17, 270e6, 300e6, "自由現金$270M、株式300M")],
         [m(2.39e9, g, 17, 150e6, 310e6, "現金転換悪化：自由現金$150M、株式310M"), m(2.39e9, g, 17, 200e6, 305e6, "自由現金$200M、株式305M")]],
    ]


def aspi_profile(p: dict) -> None:
    p["sources"].append(["S6", "初の商業規模の濃縮シリコン28バッチ完成（会社発表の転載）",
                         "https://finviz.com/news/430192/asp-isotopes-inc-announces-the-completion-of-the-first-commercial-sized-batch-of-enriched-silicon-28",
                         "2026-12-04", "IR"])
    set_fact(p, "最新案件", "12月4日、プレトリアの施設で初の商業規模の濃縮シリコン28バッチを完成し、米国の研究機関へ熱特性の研究用に出荷すると発表。今後12週間で"
                       "さらに2バッチを出荷する予定。10月26日にはRenergenの安定液体ヘリウム生産を報告。11月20日の425提出ではRenergen・Noble Africa・ENDRA取引は"
                       "提案段階で、追加資金調達も必要と説明。研究用の出荷は継続的な商業売上の確定ではない。")
    set_fact(p, "株主総会", "年次総会は12月15日（米東部時間）の予定と委任状で公表された。決議結果の会社開示は本レポートでは確認していない。通常のガバナンス日程で、"
                        "事業価値上昇イベントとして採点しない。")


SPECIALTY = {
    # id: (input file, profile editor, catalysts, businessRisk, note)
    "zeta-global-zeta": ("docs/reports/specialty-refresh-inputs-20261127.json", zeta_profile, 60.0, 48.0,
                         "12月のTealium買収と2027年見通しで標準シナリオを会社見通しに置き換えた。"),
    "asp-isotopes-aspi": ("docs/reports/specialty-refresh-inputs-20261127.json", aspi_profile, 65.0, 88.0,
                          "12月の濃縮シリコン28の初出荷は研究用で、材料と企業の評価は据え置いた。"),
    "sealsq-laes": ("docs/reports/sealsq-refresh-inputs-20261210.json", None, 65.0, 68.0,
                    "12月10日の作り直し以降に新しい会社開示はなく、株価の変化だけを反映した。TIへの権利の内容（6-K）は未確認のまま。"),
}


def refresh_specialty(materials: Path, sid: str) -> dict:
    import refresh_specialty_reports_20261127 as builder

    path, editor, catalysts, risk, note = SPECIALTY[sid]
    data = json.loads((ROOT / path).read_text(encoding="utf-8"))
    profile = next(x for x in data if x["id"] == sid) if isinstance(data, list) else data
    if editor:
        editor(profile)
    profile["quote"] = snapshot(sid)
    price = profile["quote"]["meta"]["regularMarketPrice"]
    cases = [(i["ev"] + i["cash"] - profile["debt"] - profile["nci"]) / i["shares"] for i in profile["inputs"]]
    profile["components"] = dict(valuation=common.valuation_score(price, *cases), catalysts=catalysts, businessRisk=risk)
    saved = {k: v for k, v in profile.items() if k != "quote"}
    (ROOT / "docs/reports" / f"{sid}-refresh-inputs-{DATE.replace('-', '')}.json").write_text(
        json.dumps(saved, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    builder.DATE = DATE
    result = builder.build(profile, materials)
    signal = result["signal"]
    signal["summary"] = signal["summary"] + " " + note
    publish_signal(sid, signal)
    return signal


# ---------------------------------------------------------------- Rocket Lab, Redwire, Gorilla

IRIDIUM_SHARES = 105_960_383    # Iridium 10-Q cover, 2026-07-15 (latest count found); final count not disclosed
RKLB_PER_IRDM, CASH_PER_IRDM = 0.4, 27.0


def rklb_config(cfg: dict) -> None:
    issued = IRIDIUM_SHARES * RKLB_PER_IRDM
    paid = IRIDIUM_SHARES * CASH_PER_IRDM
    cfg["sources"] = cfg["sources"] + [
        ("S4", "Iridium買収の完了（Form 8-K 添付の会社発表）", "https://www.sec.gov/Archives/edgar/data/0001819994/000175392626002444/g086077_ex99-1.htm", "2026-12-17"),
        ("S5", "Iridium 2026年2Q Form 10-Q（発行済株式数）", "https://www.sec.gov/Archives/edgar/data/0001418819/000141881926000045/irdm-20260630.htm", "2026-07-23"),
    ]
    cfg["n"] = cfg["n"] + issued
    cfg["cash"] = cfg["cash"] - paid
    cfg["debt"] = cfg["debt"] + 1.775e9
    cfg["identity"] = ("米国Long Beachを拠点とするRocket Lab Corporation。小型打上げとSpace Systemsの2事業に、12月17日に買収を完了したIridium（衛星通信）が加わった。"
                       "米国上場はNasdaq、12月決算。[S1,S2,S4]")
    cfg["capital"] = (f"9月末現金4,447.665百万USD（9月に完了したATM売出しの純収入を含む）、短期有価証券160.290百万・長期95.894百万USD。12月17日のIridium買収で"
                      f"Iridium株1株につき現金27ドルを支払った（Iridium株105.96百万株で約{paid/1e9:.2f}十億USDと推定）。買収後のプロフォーマ現金は約"
                      f"{cfg['cash']/1e9:.2f}十億USD。Iridiumの既存タームローン1.775十億USDは買収後も残る。[S2,S4,S5]")
    cfg["shares"] = (f"11月4日普通株632.020915百万株、参加型優先株40.951250百万、潜在オプション/RSU11.169834百万、残存転換株0.255585百万と担保発行株7.451200百万に、"
                     f"Iridium株主へ交付した株式（1株につき0.4000株×Iridium株105.96百万株＝約{issued/1e6:.1f}百万株、推定）を加え{cfg['n']/1e6:.3f}百万株と推定。"
                     "Iridium株数は7月15日時点の最新確認値で、交付株数の確定値は未公表。Iridiumの株式報酬の引継ぎは未反映。[S2,S4,S5]")
    cfg["finance"] = ("Iridium買収は12月17日に完了。現金部分は手元資金（9月のATM売出しの純収入を含む）で支払い、ブリッジローンは使っていない。Iridiumの2025年売上は"
                      "871.7百万USD、運用EBITDAは495百万USD（会社定義の非GAAP値）。統合後の会社見通しはまだ公表されていない。[S2,S4]")
    cfg["risks"] = ("Neutronの開発・初号機失敗、固定価格契約、Iridiumの統合と1.775十億USDの借入、顧客集中、発行株増が重要。現金増の多くは増資由来で、"
                    "本業の利益拡大と区別する。[S2,S4]")
    cfg["cases"] = [
        (2.1e9, 11, .6e9, 2.0e9, 750e6, .30, .05, "Iridium統合後の売上21億USD（通信事業約9億USDを含む）、営業利益率5%、倍率11倍。Neutronは低頻度・低寄与で、"
                                                    "統合効果も出ない条件。"),
        cfg["cases"][1],
        cfg["cases"][2],
    ]
    cfg["modelnote"] = ("評価は2028年6月末（約18か月先）。Iridium買収の完了を受け、3ケースとも通信事業を含む同じ事業範囲にそろえた。売上倍率11／18／22倍は成長オプションを"
                        "強く含む当方仮定で、同業中央値ではない。買収価格へ標準株価を合わせていない。")
    cfg["funding"] = ("期末現金0.6／0.8／1.0十億USDは、買収対価の支払い後の現金からNeutron・設備投資を賄い、通信事業の現金収入を加えた仮定。期末負債2.0十億USDは"
                      "Iridiumのタームローン1.775十億USDを含む。将来株式750／760／770百万株は買収交付株・優先転換・株式報酬を含む。追加公募の調達現金は仮定しない。")
    events = list(cfg["events"])
    events[1] = ("Iridium統合と通信事業の利益・借入", "M_AND_A", "12月17日に買収完了／統合は進行中", "C2",
                 "12月17日に買収を完了。通信事業の売上・運用EBITDAの維持、打上げ・衛星製造との相乗効果、1.775十億USDの借入の返済を確認する。")
    cfg["events"] = events
    cfg["signal"] = (None, 65, 65)
    cfg["summary"] = ("Iridium買収の完了で事業範囲を通信事業込みへそろえた。Neutronの初回は2027年以降。強い受注残と通信の現金収入を評価するが、"
                      "統合・開発・借入と高い倍率への依存を考慮。")


SPACE = {
    "rocket-lab-rklb": (rklb_config, "12月17日のIridium買収完了を反映し、悲観ケースを買収後の事業範囲へ置き換えた。買収の不確実性が解消し材料を70→65、"
                                     "通信事業の現金収入と借入を差し引きして企業を70→65とした。"),
    "redwire-rdw": (None, "11月27日以降の会社開示による前提の変更はなく、株価の変化だけを反映した。"),
    "gorilla-technology-grrr": (None, "11月27日以降の会社開示による前提の変更はなく、株価の変化だけを反映した。"),
}


def refresh_space(materials: Path, sid: str) -> dict:
    import refresh_space_gorilla_20261127 as builder

    editor, note = SPACE[sid]
    cfg = json.loads(json.dumps(next(c for c in builder.CONFIGS if c["id"] == sid)))  # deep copy (tuples become lists)
    cfg["sources"] = [tuple(s) for s in cfg["sources"]]
    cfg["cases"] = [tuple(c) for c in cfg["cases"]]
    cfg["events"] = [tuple(e) for e in cfg["events"]]
    if editor:
        editor(cfg)
    builder.DATE = DATE
    builder.quote_for = lambda c: snapshot(c["id"])
    b = builder.build_bundle(cfg)
    builder.render_reports(cfg, b)
    save_bundle(sid, b)
    _, catalysts, risk = cfg["signal"]
    signal = make_signal(sid, b, float(catalysts), float(risk), cfg["summary"] + " " + note)
    publish_signal(sid, signal)
    return signal


# ---------------------------------------------------------------- Paycloud, Murata, Credo

def crdo_config(c: dict) -> None:
    c["sources"] = [
        ("S1", "FY2027 Q2決算発表（Form 8-K 添付）", "https://www.sec.gov/Archives/edgar/data/0001807794/000162828026076473/credoq22027ex-991.htm", "2026-12-01", "FILING"),
        ("S2", "FY2027 Q1 Form 10-Q", "https://www.sec.gov/Archives/edgar/data/1807794/000162828026060111/crdo-20260801.htm", "2026-09-02", "FILING"),
        ("S3", "Q2決算の粗利率と顧客集中への市場の反応（Motley Fool）", "https://fool.com/investing/2026/12/02/why-credo-technology-group-stock-tumbled-today", "2026-12-02", "NEWS"),
        ("S4", "Q2決算説明会の要点（Zacks）", "https://zacks.com/stock/news/3038633/credo-q2-earnings-call-points-to-faster-growth-as-optics-ramp", "2026-12-02", "NEWS"),
    ]
    c["financial"] = ("最新公表決算はFY2027 Q2（2026年10月31日終了）。売上5.402億ドル（前年同期比101.5%増）、GAAP純利益1.570億ドル（希薄化EPS0.80ドル）、"
                      "非GAAP純利益2.711億ドル（同1.36ドル）、非GAAP粗利率67.6%。12月1日に発表。")
    c["guidance"] = ("FY2027 Q3（2026年11月〜2027年1月）の会社予想は売上6.45〜6.55億ドル、非GAAP粗利率65〜67%、非GAAP営業費用1.00〜1.05億ドル。"
                     "会社はFY2027通期の売上成長を85%超と説明。Q3実績の発表日は未公表。")
    c["risk"] = ("Q2はxAI1社が売上の約半分を占めたと経営陣が説明（Q1は顧客A・B比率43%・28%）。粗利率の低下見通しを受けて決算翌日に株価が下落した。"
                 "買収で現金支出・のれん・取得無形資産・条件付対価が増加。GAAPと非GAAPの差、株式報酬、顧客内製化、競争、輸出規制、サプライヤー集中がリスク。")
    c["revenues"] = [2.4e9, 3.2e9, 4.0e9]
    c["margins"] = [.22, .30, .35]
    c["multiples"] = [20, 30, 40]
    c["profits"] = [r * m for r, m in zip(c["revenues"], c["margins"])]
    c["model_note"] = ("2027年末に見るFY2028（2027年5月〜2028年4月）前後の収益力をPERで評価。売上24／32／40億USD、GAAP寄りの純利益率22／30／35%、PER20／30／40倍、"
                       "株式205／210／215百万。Q3会社予想6.5億ドル（年換算26億ドル）を足場に、AI接続需要の伸びと、売上の約半分を占める1社への集中・粗利率低下の幅を置く当方仮定。"
                       "顧客集中が強まったため、倍率は前回の25／35／45倍から下げた。会社の通期予想ではない。")
    events = list(c["events"])
    events[0] = ("FY2027 Q3決算と次四半期見通し", "WINDOWED", "2027年3月上旬の見込み（発表日は未公表）", "2027-03-01", "2027-03-15", "WINDOW",
                 "MODEL_ESTIMATE", "Q3会社予想6.45〜6.55億ドルとの比較、粗利率（会社予想65〜67%）と顧客集中、次期予想を確認。日付は過去の決算時期からの推定。",
                 "売上6.55億ドル超と良好な次期見通し、粗利率も予想上限側。", "6.45〜6.55億ドルと粗利率が会社予想内。",
                 "6.45億ドル未満、または粗利率・次期見通しの悪化。")
    c["events"] = events
    c["components"] = [None, 60, 70]


CRDO_EVENT1 = {'SUCCESS': [(3.4e9, .31), (3.6e9, .32)], 'INLINE': [(3.0e9, .29), (3.2e9, .30)], 'FAILURE': [(2.5e9, .24), (2.8e9, .27)]}
CRDO_EVENT2 = {'SUCCESS': [(3.6e9, .32), (4.0e9, .35)], 'INLINE': [(3.0e9, .29), (3.2e9, .30)], 'FAILURE': [(2.4e9, .22), (2.7e9, .25)]}
CRDO_EVENT3 = {'SUCCESS': [(3.2e9, .32), (3.2e9, .35)], 'INLINE': [(3.2e9, .28), (3.2e9, .30)], 'FAILURE': [(3.2e9, .22), (3.2e9, .25)]}


def paycloud_config(c: dict) -> None:
    c["sources"] = list(c["sources"]) + [
        ("S6", "アララメッセージへの不正アクセスに関する調査結果および再発防止策（適時開示の要約、みんかぶ）", "https://s.minkabu.jp/news/4679041", "2026-12-04", "NEWS"),
        ("S7", "アララメッセージへの不正アクセスの原因（ScanNetSecurity）", "https://scan.netsecurity.ne.jp/article/2026/12/17/57079.html", "2026-12-17", "NEWS"),
    ]
    c["risk"] = (c["risk"] + " 12月4日、子会社アララのメール配信サービス「アララメッセージ」への不正アクセスについて調査結果と再発防止策を公表。原因はサーバーのSQLインジェクションの"
                 "脆弱性で、11月時点の発表では約8,100万件のメールアドレス等が持ち出された。サービスは停止中で再開時期は未定。業績への影響額は未公表。")


JP_CREDO = {
    "credo-crdo": (crdo_config, "12月1日のQ2決算と次四半期予想を反映。売上の約半分が1社に集中したため倍率を下げ、材料を65→60、企業を65→70とした。"),
    "murata-6981": (None, "11月27日以降、業績予想の修正などの会社開示はなく、株価の変化だけを反映した。"),
    "paycloud-4015": (paycloud_config, "12月4日のアララメッセージ不正アクセスの調査結果を反映。業績影響額は未公表のため前提は据え置いた。"),
}


def refresh_jp_credo(materials: Path, sid: str) -> dict:
    import refresh_jp_credo_20261127 as builder

    editor, note = JP_CREDO[sid]
    if not hasattr(builder, "ALL_CONFIGS"):
        builder.ALL_CONFIGS = list(builder.CONFIGS)
    original = next(c for c in builder.ALL_CONFIGS if c["id"] == sid)
    c = dict(original)
    if editor:
        editor(c)
    q = snapshot(sid)
    price = q["meta"]["regularMarketPrice"]
    cases = [p * m / n for p, m, n in zip(c["profits"], c["multiples"], c["shares"])]
    comps = list(c["components"])
    comps[0] = common.valuation_score(price, *cases)
    c["components"] = comps
    base_inputs = builder.event_inputs

    def event_inputs(cfg, index, outcome):
        if cfg["id"] == "credo-crdo":
            table = [CRDO_EVENT1, CRDO_EVENT2, CRDO_EVENT3][index - 1]
            return [(r, m, cfg["multiples"][1], cfg["shares"][1]) for r, m in table[outcome]]
        return base_inputs(cfg, index, outcome)

    builder.event_inputs = event_inputs
    builder.CONFIGS = [c]
    builder.DATE = DATE
    builder.FROZEN = common.now()
    builder.QUOTE_NOTE = "直近の取引日の終値。"
    builder.REVISION_WORD = "最新の会社開示と株価で更新"
    builder.INTEGRATION_PATH = None
    builder.quote_for = lambda cfg: snapshot(cfg["id"])
    integration = builder.build(materials)
    builder.event_inputs = base_inputs
    b = load_bundle(sid)
    for claim in b["claims"]:
        if claim["classification"] == "MODEL_ESTIMATE" and not claim.get("calculation_id"):
            claim["calculation_id"] = "event_date_estimate_from_past_reporting_cycle"
    save_bundle(sid, b)
    signal = integration[sid]["signal"]
    signal["summary"] = signal["summary"] + " " + note
    publish_signal(sid, signal)
    return signal


# ---------------------------------------------------------------- SpaceX, Tesla, Anthropic, AST SpaceMobile

US_ASOF = "2026-12-21T21:00:00+00:00"
CLOSE_NOTE = "米国市場の2026年12月21日終値。"


def _fix_close_wording(sid: str) -> None:
    replacements = [
        ("米国取引時間中の時点値で終値とは限らない。", CLOSE_NOTE),
        ("時点値で終値とは限りません。", "米国市場の終値です。"),
        ("市場価格（日足・時点値）", "市場価格（日足・終値）"),
        ("市場の時点値", "市場の終値"),
        (DATE + "／時点値", DATE + "／12月21日終値"),
        ("2026/11/30終値", "2026/12/21終値"),
        ("基準株価は2026-11-30終値", "基準株価は2026-12-21終値"),
        ("data/report-inputs/ast-spacemobile-20261201.json", "data/report-inputs/ast-spacemobile-20261222.json"),
    ]
    b = load_bundle(sid)
    text = json.dumps(b, ensure_ascii=False)
    for old, new in replacements:
        text = text.replace(old, new)
    save_bundle(sid, json.loads(text))
    for page in ("company", "valuation", "catalysts"):
        path = ROOT / "stocks" / sid / f"{page}.html"
        html = path.read_text(encoding="utf-8")
        for old, new in replacements:
            html = html.replace(old, new)
        path.write_text(html, encoding="utf-8")
    md = ROOT / "docs/reports" / f"{sid}.md"
    if md.exists():
        text = md.read_text(encoding="utf-8")
        for old, new in replacements:
            text = text.replace(old, new)
        md.write_text(text, encoding="utf-8")


def _input_copy(path: str, new_name: str, edit) -> Path:
    data = json.loads((ROOT / path).read_text(encoding="utf-8"))
    for c in (data if isinstance(data, list) else [data]):
        c["price"], c["price_as_of"] = common.CLOSES[c["id"]]
        c["source_cutoff"] = common.now()
        c["as_of"] = DATE
        edit(c)
    out = ROOT / "data/report-inputs" / new_name
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def _note(sid: str, note: str) -> None:
    signals = json.loads((ROOT / "data/signals.json").read_text(encoding="utf-8"))
    signal = signals["signals"][sid]
    signal["summary"] = signal["summary"] + " " + note
    publish_signal(sid, signal)


MERGER_SOURCE = ["S6", "Tesla・SpaceXの合併協議終了（Al Jazeera）",
                 "https://www.aljazeera.com/economy/2026/12/7/tesla-spacex-merger-fails-to-take-off-amid-valuation-roadblock",
                 "2026-12-07", "NEWS"]


def _spacex_tesla_edit(c: dict) -> None:
    c["sources"] = c["sources"] + [MERGER_SOURCE]
    if c["id"] == "tesla-tsla":
        c["risk"] = (c["risk"] + " 12月7日、SpaceXとの合併協議が評価額で合意できず終了したとForm 8-Kで開示。同日の株価は約10%下落し、"
                     "合併期待の上乗せが剥落した。両社の取引（Megapack販売、TeslaのSpaceX株保有、Terafab）は続く。[S6]")
    else:
        c["risk"] = (c["risk"] + " 12月7日、Teslaとの合併協議が評価額で合意できず終了。SpaceXは単独での戦略を続けると説明した。[S6]")


def refresh_spacex_tesla(materials: Path) -> dict:
    import generate_spacex_tesla_reports as gen

    gen.DATE = DATE
    gen.INPUT = _input_copy("data/report-inputs/spacex-tesla-20261128.json", "spacex-tesla-20261222.json", _spacex_tesla_edit)
    gen.main()
    out = {}
    for sid, note in [("tesla-tsla", "12月7日のSpaceXとの合併協議終了を反映。事業の前提は変えず、合併期待の剥落で株価が下がった分を評価に反映した。"),
                      ("spacex-spcx", "12月7日のTeslaとの合併協議終了を反映。事業の前提は変えていない。")]:
        _fix_close_wording(sid)
        _note(sid, note)
        out[sid] = json.loads((ROOT / "data/signals.json").read_text(encoding="utf-8"))["signals"][sid]
    return out


def _anthropic_edit(c: dict) -> None:
    c["market_context"] = dict(observed_low=73.85, observed_high=155.99, observed_sessions=22, benchmark="S&P 500 (^GSPC)",
                               benchmark_as_of=US_ASOF, benchmark_twenty_sessions_earlier_close=6910.39013671875,
                               benchmark_last_close=7349.16015625, benchmark_return_20d=(7349.16015625 / 6910.39013671875 - 1) * 100)
    c["sources"] = c["sources"] + [
        ["S9", "Nasdaq-100への採用（12月21日、IBTimes）", "https://ibtimes.com/anthropic-nasdaq-100-index-inclusion-etf-demand-3811067", "2026-12-11", "NEWS"],
        ["S10", "最初の売却制限解除（12月15日、Finimize）", "https://finimize.com/content/anthropics-lockup-expiry-puts-its-hot-ipo-to-the-test", "2026-12-15", "NEWS"],
    ]
    c["capital"] = (c["capital"] + " 12月15日に最初の売却制限が解除され、最大約3.03億株が売却可能になったと報道された（解除は今後も段階的に続く）。"
                    "12月21日にNasdaq-100へ採用され、連動ファンドの買いは約127〜187億ドルと試算されている（会社の開示ではない）。[S9,S10]")


def refresh_anthropic(materials: Path) -> dict:
    import generate_anthropic_reports as gen

    gen.DATE = DATE
    gen.INPUT = _input_copy("data/report-inputs/anthropic-20261128.json", "anthropic-20261222.json", _anthropic_edit)
    gen.main()
    _fix_close_wording("anthropic-ant")
    _note("anthropic-ant", "12月15日の売却制限解除と12月21日のNasdaq-100採用を反映。株価が楽観ケースを上回ったため株価評価が上限になった。"
                           "事業の前提（売上・倍率・株式数）は変えていない。")
    return json.loads((ROOT / "data/signals.json").read_text(encoding="utf-8"))["signals"]["anthropic-ant"]


def _ast_edit(c: dict) -> None:
    c["sources"] = c["sources"] + [
        ["S10", "FirstNetとの音声・データのハンドオフ統合（会社発表の転載）",
         "https://finviz.com/news/434386/ast-spacemobile-and-firstnet-built-with-att-advance-public-safety-service-readiness-with-seamless-voice-and-data-handoff-integration",
         "2026-12-16", "IR"],
        ["S11", "AT&T網との音声・データのハンドオフ統合（会社発表の転載）",
         "https://finviz.com/news/432815/ast-spacemobile-and-att-advance-us-service-readiness-with-seamless-voice-and-data-handoff-integration",
         "2026-12-11", "IR"],
    ]
    event = c["events"][1]
    event["description"] = (event["description"] + " 12月11日にAT&Tの地上網、16日に公共安全網FirstNetとの間で、通話とデータを途切れずに衛星へ"
                            "引き継ぐ統合を発表した（米国のゲートウェイ7か所）。商用サービスの開始日と料金はまだ公表されていない。")


def refresh_ast(materials: Path) -> dict:
    import generate_ast_spacemobile_reports as gen

    gen.DATE = DATE
    gen.INPUT = _input_copy("data/report-inputs/ast-spacemobile-20261201.json", "ast-spacemobile-20261222.json", _ast_edit)
    saved = sys.argv
    sys.argv = [saved[0], "--materials", str(materials)]
    try:
        gen.main()
    finally:
        sys.argv = saved
    _fix_close_wording("ast-spacemobile-asts")
    _note("ast-spacemobile-asts", "12月のAT&T網・FirstNetとのハンドオフ統合を反映。商用開始日は未公表のため前提は据え置いた。")
    return json.loads((ROOT / "data/signals.json").read_text(encoding="utf-8"))["signals"]["ast-spacemobile-asts"]


REFRESHERS = {
    "spacex-tesla": refresh_spacex_tesla,
    "anthropic-ant": refresh_anthropic,
    "ast-spacemobile-asts": refresh_ast,
    **{sid: (lambda m, sid=sid: refresh_jp_credo(m, sid)) for sid in JP_CREDO},
    **{sid: (lambda m, sid=sid: refresh_space(m, sid)) for sid in SPACE},
    **{sid: (lambda m, sid=sid: refresh_specialty(m, sid)) for sid in SPECIALTY},
    "eli-lilly-lly": refresh_lly,
    "coreweave-crwv": refresh_crwv,
    "abcellera-abcl": lambda m: refresh_biopharma(m, "abcellera-abcl"),
    "moonlake-mltx": lambda m: refresh_biopharma(m, "moonlake-mltx"),
    **{sid: (lambda m, sid=sid: refresh_jp_electrical(m, sid)) for sid in JP_ELECTRICAL},
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--materials", type=Path, default=common.MATERIALS)
    args = parser.parse_args()
    common.MATERIALS = args.materials
    for sid in args.ids or list(REFRESHERS):
        result = REFRESHERS[sid](args.materials)
        for name, signal in (result.items() if "position" not in result else [(sid, result)]):
            print(name, signal["position"], signal["zone"], signal["components"])


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
