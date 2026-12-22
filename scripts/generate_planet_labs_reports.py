"""Create Planet Labs' three standard reports from one frozen evidence/model snapshot.

Run: python scripts/generate_planet_labs_reports.py [--materials DIR]
Uses the supplied v6.2 templates (report-generation-materials) and the shared SOTP
bundle builder. No network calls. Inputs: data/report-inputs/planet-labs-20261209.json
"""
from __future__ import annotations
import argparse
import json
import re
from pathlib import Path
from datetime import datetime, timezone
import generate_spacex_tesla_reports as shared
from generate_eli_lilly_reports import esc, detail
from report_support.bundle_validator import Validator, validate_html

ROOT = Path(__file__).resolve().parents[1]
DATE = '2026-12-09'
INPUT = ROOT / 'data/report-inputs/planet-labs-20261209.json'
EARNINGS_DATE = '2026-12-10'

# Extra evidence attached to claims built by the shared builder.
EXTRA_SOURCES = {
    'IDENTITY': ['S3'], 'BUSINESS': ['S3'], 'CAPITAL': ['S4'], 'FUNDING': ['S4'], 'RISK': ['S7'],
    'GUIDANCE': ['S7'], 'COMPETITION': ['S3'], 'C1': ['S7'], 'C2': ['S3', 'S8'], 'C2_CONDITIONS': ['S3'],
    'C3': ['S6'], 'C3_CONDITIONS': ['S6'],
}
PUBLISHERS = {'S2': ('SEC', True), 'S4': ('SEC', True), 'S6': ('Euronews', False), 'S7': ('Benzinga', False)}
PROB_TEXT = '悲観30%／標準50%／楽観20%'


def make_report(c):
    shared.DATE = DATE
    b, s = shared.make_bundle(c)
    b['meta'].update(benchmark=None, fiscal_year_end=c['fiscal'], exchange=c['exchange'])
    claims = {x['id']: x for x in b['claims']}
    for cid, refs in EXTRA_SOURCES.items():
        claims[cid]['source_ids'] = list(dict.fromkeys(claims[cid]['source_ids'] + refs))
    comp = s['components']
    claims['SIGNAL']['statement'] = (
        f'現在株価評価{comp["valuation"]}、カタリスト{comp["catalysts"]}、企業基盤リスク{comp["businessRisk"]}。'
        f'60/25/15%で総合{s["position"]}、{s["zone"]}。株価スコアは悲観→標準を0→50、標準→楽観を50→100で補間し、'
        '売上倍率の主観性と株式報酬・転換社債による希薄化の不確実性で5点加算、0〜100へ制限。カタリスト50は、'
        '3Q売上の会社見通しが2Qより低く株価も高値から大きく下げて期待が一部剥落した一方、12月10日の決算と衛星サービス受注で'
        '上下どちらにも動き得るとの主観評価。企業基盤リスク45は、8.65億ドルの現金・短期投資、継続型ACV98%、調整後EBITDA黒字の'
        '一方、政府向け依存・大型案件の時期・転換社債を抱えることを根拠とする主観評価。日々の株価から自動再計算しない。')
    claims['PROB']['statement'] = (PROB_TEXT.replace('／', '・') + '。継続型の契約と黒字化した調整後EBITDAを踏まえ標準を厚く置くが、'
                                   '政府予算と大型案件の時期の不確実性から悲観も30%置く粗い主観配分で、統計的成功率ではない。')
    claims['PROB']['calculation_id'] = 'subjective 0.30+0.50+0.20=1'

    def claim(id, text, kind='CONFIRMED', refs=('S1', 'S2'), formula=None):
        b['claims'].append(dict(id=id, statement=text, classification=kind, as_of=DATE, source_ids=list(refs),
                                calculation_id=formula, confidence='HIGH' if kind == 'CONFIRMED' else 'LOW'))
    claim('SAT_SERVICES', 'FY2026の4Qにスウェーデン軍と複数年・1億ドル台前半の契約を結び、12か月で3件目の衛星サービス契約となった。'
          '5月に打ち上げた同国初の主権衛星を2Qに引き渡した。', refs=('S3', 'S8', 'S1'))
    claim('BERLIN', '12月2日にベルリンの衛星工場を開所。ここで作る最初のPelicanは2026年中に完成させ、2027年初めにIsar Aerospaceの'
          'ロケットで打ち上げる予定と報じられた。', refs=('S6', 'S1'))
    claim('Q3_DATE', f'3Q（8〜10月）決算の発表予定日は{EARNINGS_DATE}（米国時間）。株価は11月下旬に52週安値付近まで下げた。',
          'CONFIRMED', ('S7',))
    b['guide']['section_claim_ids']['sec3'] += ['SAT_SERVICES', 'BERLIN']
    b['guide']['section_claim_ids']['sec7'] += ['Q3_DATE']

    # The next catalyst has a confirmed date; the others remain ongoing.
    first = b['catalyst_report']['catalysts'][0]
    first.update(category='EARNINGS', status='SCHEDULED')
    first['date'] = dict(display_text=f'{EARNINGS_DATE}（米国時間）発表予定', start_date=EARNINGS_DATE, end_date=EARNINGS_DATE,
                         precision='EXACT', basis='CONFIRMED', confidence='MEDIUM', timezone='America/New_York', source_ids=['S7'])
    first['source_ids'] = ['S1', 'S2', 'S7']
    first['claim_ids'].append('Q3_DATE')
    b['catalyst_report']['catalysts'][1]['category'] = 'CONTRACT'

    b['validation_summary']['messages'] = [
        '将来の売上・利益率・倍率・確率・資金・株式数は当方仮定で、会社予想や市場予想ではない。',
        '財務数値は会社の2Q決算発表（財務諸表付き）で確認。発行済株式数と転換社債の条件はSEC提出書類（10-Q・8-K）を検索ツールの抜粋で確認し、'
        '原文の全文は取得できなかった。株式報酬の潜在株約2,500万株は概算。',
        '3Q決算（12月10日発表予定）の前の分析で、発表後に再計算が必要。独立DCF・同業倍率・市場コンセンサスは未取得。',
        c['liquidity']]
    b['validation_summary']['warn_count'] = len(b['validation_summary']['messages'])
    for source in b['sources']:
        if source['id'] in PUBLISHERS:
            name, primary = PUBLISHERS[source['id']]
            source.update(publisher=name, is_primary=primary)
        elif source['id'] != 'S5':
            source.update(publisher=c['formal'])
        source['supports_claim_ids'] = [x['id'] for x in b['claims'] if source['id'] in x['source_ids']]
    s['summary'] = ('事業別SOTP（データ購読・衛星サービス）の条件付き評価。3Q決算前の時点で、継続型データ事業と衛星サービスの成長、'
                    '転換社債・株式報酬の希薄化を総合。会社の成功確率や売買推奨ではない。')
    return b, s


def enrich_factory(c, b):
    def stat(value, label, note):
        return f'<div class="stat"><div class="stat-value">{value}</div><div class="stat-label">{label}</div><div class="stat-note">{note}</div></div>'
    claims = {x['id']: x['statement'] for x in b['claims']}
    old_prob = '悲観35%／標準45%／楽観20%'

    def enrich(filename, mapping):
        # Shares are in the hundreds of millions; show 億株 instead of 0.4x十億株.
        mapping = {k: re.sub(r'(\d+\.\d+)十億株', lambda m: f'{float(m.group(1)) * 10:.2f}億株', v).replace(old_prob, PROB_TEXT)
                   if isinstance(v, str) else v for k, v in mapping.items()}
        if 'EXCHANGE' in mapping:
            mapping['EXCHANGE'] = 'NYSE／USD'
        if filename == 'company.html':
            mapping['HERO_TAGS'] = ''.join(f'<span class="hero-tag">{esc(x)}</span>' for x in ['NYSE', 'USD', c['industry']])
            mapping['HERO_STATS'] = ''.join([
                stat(shared.usd(c['price']), '評価基準株価', '2026/12/9終値 [S5]'),
                stat('$116.1M', 'FY2027 2Q売上', '2026年5〜7月／前年比+58% [S1]'),
                stat('−$13.5M', 'FY2027 2Q営業損益', '調整後EBITDAは+1,390万 [S1]'),
                stat(f'${(c["cash"] + c["securities"]) / 1e9:.2f}B', '現金・短期投資', '7月末／制限現金を除く [S1]')])
            mapping['SEC3_CONTENT'] += shared.boxes([('衛星サービスの実績', claims['SAT_SERVICES']), ('欧州の生産拠点', claims['BERLIN'])])
            mapping['SEC6_CONTENT'] = mapping['SEC6_CONTENT'].replace(esc('監督付きと無人運行'), esc('試験・配備・サービス提供・課金'))
        if filename == 'valuation.html':
            mapping['METHOD'] = '事業別EV/Sales（SOTP）／現金・転換社債・希薄化'
            mapping['DEEPDIVE_DETAILS'] += detail('転換社債とキャップドコールの扱い', esc(c['capital']) +
                                                  '<p>楽観ケースの1株価値は転換価格11.95ドルを上回ります。転換時は約3,849万株が増えますが、'
                                                  'キャップドコールが18.04ドルまで増加分を相殺するため、元本を負債とした計算と大きくは変わりません。</p>')
        if filename == 'catalysts.html':
            mapping['REPORT_STATUS'] = '決算・衛星サービス・新衛星とAIの3材料を確認'
            mapping['DATE_CONFIDENCE'] = '発表予定日は報道で確認（中程度）'
            events = b['catalyst_report']['catalysts']
            rows = []
            for e in events:
                when = e['date']['start_date'] or '進行中'
                note = '決算発表と通期見通しの更新。' if e['date']['start_date'] else '各決算・公式開示で確認。確定日は未確認。'
                rows.append(f'<div class="time-row"><div class="time-date">{esc(when)}</div><div class="time-dot"></div>'
                            f'<div class="time-body"><b>{esc(e["title"])}</b><p>{note}</p></div></div>')
            mapping['TIMELINE_ROWS'] = ''.join(rows)
            mapping['DEPENDENCY_ROWS'] = ('<p>C1（決算）とC3（新衛星・AI）は同じデータ購読・解析の売上に重なり、C2（衛星サービス）も同じ衛星網・工場・'
                                          '資金を共有するため、全体は共通SOTPの1群で評価します。個別の価格幅・割合は合算しません。</p>'
                                          '<p>全体逆算は現在の評価株式、価格シナリオは将来株式を使い、現金条件も変えるため株価帯の位置とは一致しません。</p>')
        return mapping
    return enrich


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--materials', type=Path, default=ROOT.parent / 'report-generation-materials')
    shared.MATERIALS = parser.parse_args().materials
    c = json.loads(INPUT.read_text(encoding='utf-8'))[0]
    b, s = make_report(c)
    result = Validator(b).run()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result['fail_count']:
        raise SystemExit(1)
    shared.render_reports(c, b, enrich=enrich_factory(c, b))
    paths = [ROOT / 'stocks' / c['id'] / f'{key}.html' for key in ['company', 'valuation', 'catalysts']]
    problems = validate_html(paths)
    if problems:
        raise RuntimeError(problems)
    (ROOT / 'data/reports' / f'{c["id"]}.json').write_text(json.dumps(b, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    stocks = json.loads((ROOT / 'data/stocks.json').read_text(encoding='utf-8'))
    signals = json.loads((ROOT / 'data/signals.json').read_text(encoding='utf-8'))
    for stock in stocks['stocks']:
        if stock['id'] == c['id']:
            stock['reportAsOf'] = DATE
            stock['reportRevision'] = s['reportRevision']
            for report in stock['reports'].values():
                report['available'] = True
    signals['signals'][c['id']] = s
    signals['updatedAt'] = datetime.now(timezone.utc).isoformat()
    (ROOT / 'data/stocks.json').write_text(json.dumps(stocks, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (ROOT / 'data/signals.json').write_text(json.dumps(signals, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (ROOT / 'docs/reports' / f'{c["id"]}.md').write_text(
        '# プラネット・ラボ（PL）レポート作成記録\n\n分析基準日 ' + DATE + '。最新決算はFY2027 2Q（2026年5〜7月、9月3日発表）。'
        '基準株価は2026-12-09終値。3Q決算は' + EARNINGS_DATE + '発表予定のため、発表後に再生成する。\n\n'
        + '\n\n'.join(x['id'] + ' ' + x['title'] + '\n' + x['url'] for x in b['sources'])
        + '\n\n再生成: `python scripts/generate_planet_labs_reports.py --materials <report-generation-materials>`\n\n'
        '前提は `data/report-inputs/planet-labs-20261209.json`。会計年度は1月末締めで、2027年末の評価にはFY2028（2027年2月〜2028年1月）の売上を使う。'
        '発行済はClass A＋Class B（8月27日）、株式報酬の潜在株は約2,500万株の概算。2030年転換社債は基準株価が転換価格11.95ドルを下回るため元本4.6億ドルを負債扱い。'
        'SECのサイトは自動取得を拒否したため、10-Q・8-Kの数値は検索ツールの抜粋で確認した。財務諸表は会社の決算発表PDFで確認。'
        '将来の売上・倍率・確率・資金・株式数は当方仮定。\n', encoding='utf-8')
    print('PL cases:', [round(x['price'], 2) for x in b['scenario']['cases']], 'signal:', s['position'], s['zone'])


if __name__ == '__main__':
    main()
