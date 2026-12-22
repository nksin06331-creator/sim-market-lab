"""Create Planet Labs' three standard reports from one frozen evidence/model snapshot.

Run: python scripts/generate_planet_labs_reports.py [--materials DIR]
Uses the supplied v6.2 templates (report-generation-materials) and the shared SOTP
bundle builder. No network calls. Inputs: data/report-inputs/planet-labs-20261222.json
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
DATE = '2026-12-22'
INPUT = ROOT / 'data/report-inputs/planet-labs-20261222.json'
NEXT_EARNINGS = '2027-03'  # expected month, not confirmed

# Extra evidence attached to claims built by the shared builder.
EXTRA_SOURCES = {
    'IDENTITY': ['S3'], 'BUSINESS': ['S3'], 'CAPITAL': ['S4'], 'FUNDING': ['S4'], 'RISK': ['S7'],
    'GUIDANCE': ['S7'], 'COMPETITION': ['S3'], 'C1': ['S7'], 'C2': ['S3', 'S8'], 'C2_CONDITIONS': ['S3'],
    'C3': ['S6'], 'C3_CONDITIONS': ['S6'],
}
PUBLISHERS = {'S2': ('SEC', True), 'S4': ('SEC', True), 'S6': ('Euronews', False), 'S7': ('Benzinga', False)}
PROB_TEXT = '悲観25%／標準50%／楽観25%'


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
        '同社最大の4.508億ユーロ契約で衛星サービスの数年分の需要が見えた一方、4Q売上見通しが市場の期待に届かず、大型契約の計上時期も未定で'
        '上下どちらにも動き得るとの主観評価（前回50から引き上げ）。企業基盤リスク50は、7.85億ドルの現金・短期投資、継続型ACV98%、'
        '通期の調整後EBITDA見通しの引き上げの一方、政府向け依存・大型案件の実行・転換社債を抱えることを根拠とする主観評価（前回45）。日々の株価から自動再計算しない。')
    claims['PROB']['statement'] = (PROB_TEXT.replace('／', '・') + '。継続型の契約と黒字の調整後EBITDAを踏まえ標準を厚く置き、'
                                   '大型契約の獲得で楽観を25%へ上げた。政府予算と契約の実行の不確実性から悲観も25%置く粗い主観配分で、統計的成功率ではない。')
    claims['PROB']['calculation_id'] = 'subjective 0.25+0.50+0.25=1'

    def claim(id, text, kind='CONFIRMED', refs=('S1', 'S2'), formula=None):
        b['claims'].append(dict(id=id, statement=text, classification=kind, as_of=DATE, source_ids=list(refs),
                                calculation_id=formula, confidence='HIGH' if kind == 'CONFIRMED' else 'LOW'))
    claim('SAT_SERVICES', 'FY2026の4Qにスウェーデン軍と複数年・1億ドル台前半の契約を結び、12か月で3件目の衛星サービス契約となった。'
          '5月に打ち上げた同国初の主権衛星を2Qに引き渡した。', refs=('S3', 'S8', 'S1'))
    claim('BERLIN', '12月2日にベルリンの衛星工場を開所。ここで作る最初のPelicanは2026年中に完成させ、2027年初めにIsar Aerospaceの'
          'ロケットで打ち上げる予定と報じられた。', refs=('S6', 'S1'))
    claim('BIG_DEAL', '11月に欧州の防衛・情報機関と、専用の衛星能力・データ・解析を提供する4.508億ユーロの複数年契約を結んだ。同社最大の契約で、'
          '3Q末のRPO 7.154億ドル・バックログ7.781億ドルには含まれない。契約期間と年ごとの売上計上額は公表されていない。', refs=('S1',))
    claim('Q3_REACTION', '12月10日の3Q決算後、4Q売上見通しが市場予想を下回ったとして株価が下げる場面があった。次の4Q決算は2027年3月ごろの見込みで、日付は未確定。',
          'CONFIRMED', ('S7', 'S1'))
    b['guide']['section_claim_ids']['sec3'] += ['SAT_SERVICES', 'BERLIN', 'BIG_DEAL']
    b['guide']['section_claim_ids']['sec7'] += ['BIG_DEAL', 'Q3_REACTION']

    # The next earnings date is expected but not confirmed; keep it as a month window.
    first = b['catalyst_report']['catalysts'][0]
    first.update(category='EARNINGS', status='UNCONFIRMED')
    first['date'] = dict(display_text='2027年3月ごろ（未確定）', start_date='2027-03-01', end_date='2027-03-31',
                         precision='MONTH', basis='ESTIMATED', confidence='LOW', timezone='America/New_York', source_ids=['S1'])
    first['source_ids'] = ['S1', 'S2', 'S7']
    first['claim_ids'].append('Q3_REACTION')
    second = b['catalyst_report']['catalysts'][1]
    second['category'] = 'CONTRACT'
    second['claim_ids'].append('BIG_DEAL')

    b['validation_summary']['messages'] = [
        '将来の売上・利益率・倍率・確率・資金・株式数は当方仮定で、会社予想や市場予想ではない。',
        '財務数値は会社の3Q決算発表（財務諸表付き）で確認。株式数は3Qの加重平均で、期末の発行済株式数ではない。転換社債の条件はSEC提出書類を'
        '検索ツールの抜粋で確認した。株式報酬の潜在株約2,500万株は概算。',
        '4.508億ユーロ契約の期間・年ごとの計上額は未公表で、衛星サービス売上への配分は当方仮定。独立DCF・同業倍率・市場コンセンサスは未取得。',
        c['liquidity']]
    b['validation_summary']['warn_count'] = len(b['validation_summary']['messages'])
    for source in b['sources']:
        if source['id'] in PUBLISHERS:
            name, primary = PUBLISHERS[source['id']]
            source.update(publisher=name, is_primary=primary)
        elif source['id'] != 'S5':
            source.update(publisher=c['formal'])
        source['supports_claim_ids'] = [x['id'] for x in b['claims'] if source['id'] in x['source_ids']]
    s['summary'] = ('事業別SOTP（データ購読・衛星サービス）の条件付き評価。3Q決算と4.508億ユーロ契約を反映し、継続型データ事業と衛星サービスの成長、'
                    '転換社債・株式報酬の希薄化を総合。会社の成功確率や売買推奨ではない。')
    return b, s


def enrich_factory(c, b):
    def stat(value, label, note):
        return f'<div class="stat"><div class="stat-value">{value}</div><div class="stat-label">{label}</div><div class="stat-note">{note}</div></div>'
    claims = {x['id']: x['statement'] for x in b['claims']}
    old_prob = '悲観30%／標準50%／楽観20%'

    def enrich(filename, mapping):
        # Shares are in the hundreds of millions; show 億株 instead of 0.4x十億株.
        mapping = {k: re.sub(r'(\d+\.\d+)十億株', lambda m: f'{float(m.group(1)) * 10:.2f}億株', v).replace(old_prob, PROB_TEXT)
                   if isinstance(v, str) else v for k, v in mapping.items()}
        if 'EXCHANGE' in mapping:
            mapping['EXCHANGE'] = 'NYSE／USD'
        if filename == 'company.html':
            mapping['HERO_TAGS'] = ''.join(f'<span class="hero-tag">{esc(x)}</span>' for x in ['NYSE', 'USD', c['industry']])
            mapping['HERO_STATS'] = ''.join([
                stat(shared.usd(c['price']), '評価基準株価', '2026/12/21終値 [S5]'),
                stat('$107.1M', 'FY2027 3Q売上', '2026年8〜10月／前年比+32% [S1]'),
                stat('−$22.1M', 'FY2027 3Q営業損益', '調整後EBITDAは+930万 [S1]'),
                stat(f'${(c["cash"] + c["securities"]) / 1e9:.2f}B', '現金・短期投資', '10月末／制限現金を除く [S1]')])
            mapping['SEC3_CONTENT'] += shared.boxes([('衛星サービスの実績', claims['SAT_SERVICES']), ('同社最大の契約', claims['BIG_DEAL']), ('欧州の生産拠点', claims['BERLIN'])])
            mapping['SEC6_CONTENT'] = mapping['SEC6_CONTENT'].replace(esc('監督付きと無人運行'), esc('試験・配備・サービス提供・課金'))
        if filename == 'valuation.html':
            mapping['METHOD'] = '事業別EV/Sales（SOTP）／現金・転換社債・希薄化'
            mapping['DEEPDIVE_DETAILS'] += detail('転換社債とキャップドコールの扱い', esc(c['capital']) +
                                                  '<p>基準株価14.14ドルは転換価格11.95ドルを上回ります。転換時は約3,849万株が増えますが、'
                                                  'キャップドコールが18.04ドルまで増加分を相殺するため、元本を負債とした計算と大きくは変わりません。'
                                                  '1株価値が18.04ドルを超える範囲では、相殺しきれない希薄化が残ります。</p>')
        if filename == 'catalysts.html':
            mapping['REPORT_STATUS'] = '3Q決算と大型契約を反映し、次の決算・衛星サービス・新衛星とAIの3材料を確認'
            mapping['DATE_CONFIDENCE'] = '次の決算日は未確定（2027年3月ごろの見込み）'
            events = b['catalyst_report']['catalysts']
            rows = []
            for e in events:
                when = '2027年3月ごろ' if e['date']['start_date'] else '進行中'
                note = '4Q決算とFY2028見通し。日付は未確定。' if e['date']['start_date'] else '各決算・公式開示で確認。確定日は未確認。'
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
        '# プラネット・ラボ（PL）レポート作成記録\n\n分析基準日 ' + DATE + '。最新決算はFY2027 3Q（2026年8〜10月、12月10日発表）。'
        '基準株価は2026-12-21終値。次の4Q決算は2027年3月ごろの見込み（未確定）。\n\n'
        + '\n\n'.join(x['id'] + ' ' + x['title'] + '\n' + x['url'] for x in b['sources'])
        + '\n\n再生成: `python scripts/generate_planet_labs_reports.py --materials <report-generation-materials>`\n\n'
        '前提は `data/report-inputs/planet-labs-20261222.json`（前回は20261209）。会計年度は1月末締めで、2027年末の評価にはFY2028（2027年2月〜2028年1月）の売上を使う。'
        '株式数は3Qの加重平均、株式報酬の潜在株は約2,500万株の概算。2030年転換社債はキャップドコールで希薄化が相殺されるため元本4.6億ドルを負債扱い。'
        'SECのサイトは自動取得を拒否したため、10-Q・8-Kの数値は検索ツールの抜粋で確認した。財務諸表は会社の決算発表PDFで確認。'
        '将来の売上・倍率・確率・資金・株式数は当方仮定。\n', encoding='utf-8')
    print('PL cases:', [round(x['price'], 2) for x in b['scenario']['cases']], 'signal:', s['position'], s['zone'])


if __name__ == '__main__':
    main()
