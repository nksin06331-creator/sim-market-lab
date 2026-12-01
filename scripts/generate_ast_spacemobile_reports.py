"""Create AST SpaceMobile's three standard reports from one frozen evidence/model snapshot.

Run: python scripts/generate_ast_spacemobile_reports.py [--materials DIR]
Uses the supplied v6.2 templates (report-generation-materials) and the shared SOTP
bundle builder. No network calls. Inputs: data/report-inputs/ast-spacemobile-20261201.json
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
DATE = '2026-12-01'
INPUT = ROOT / 'data/report-inputs/ast-spacemobile-20261201.json'

# Extra evidence attached to claims built by the shared builder.
EXTRA_SOURCES = {
    'IDENTITY': ['S9'], 'BUSINESS': ['S9'], 'CAPITAL': ['S3'], 'RISK': ['S8'],
    'COMPETITION': ['S9'], 'ASSETS': ['S9'], 'C1': ['S7', 'S8'], 'C1_CONDITIONS': ['S7'],
    'FUNDING': ['S6'],
}
PUBLISHERS = {'S6': ('楽天グループ', True), 'S8': ('NASASpaceFlight.com', False)}


def make_report(c):
    shared.DATE = DATE
    b, s = shared.make_bundle(c)
    b['meta']['benchmark'] = None
    claims = {x['id']: x for x in b['claims']}
    for cid, refs in EXTRA_SOURCES.items():
        claims[cid]['source_ids'] = list(dict.fromkeys(claims[cid]['source_ids'] + refs))
    comp = s['components']
    claims['SIGNAL']['statement'] = (
        f'現在株価評価{comp["valuation"]}、カタリスト{comp["catalysts"]}、企業基盤リスク{comp["businessRisk"]}。'
        f'60/25/15%で総合{s["position"]}、{s["zone"]}。株価スコアは悲観→標準を0→50、標準→楽観を50→100で補間し、'
        '売上倍率・希薄化・事業化の不確実性で5点加算、0〜100へ制限。カタリスト60は、打上げ・商用化の材料が多い一方、'
        '直近の大幅下落で期待の一部が剥落したとの主観評価。企業基盤リスク80は、商用売上が小さく、大規模投資と追加調達・'
        '打上げ依存が大きいことを根拠とする主観評価。日々の株価から自動再計算しない。')
    claims['PROB']['statement'] = ('悲観35%・標準45%・楽観20%。商用化前で打上げ・資金の不確実性が大きいため下側を厚く置く粗い主観配分で、'
                                   '統計的成功率ではない。')
    def claim(id, text, kind='CONFIRMED', refs=('S1', 'S2'), formula=None):
        b['claims'].append(dict(id=id, statement=text, classification=kind, as_of=DATE, source_ids=list(refs),
                                calculation_id=formula, confidence='HIGH' if kind == 'CONFIRMED' else 'LOW'))
    claim('BLACKLIFT', '11月に自社ロケットBlacklift（20トン級・再使用型、Firefly AerospaceのMirandaエンジン使用）の開発を発表。'
          'ライセンス対価は現金4億ドルと株式約10〜14百万株、ほかサービス料2.5億・エンジン代2.5億。初飛行目標は2028年。', refs=('S4', 'S2'))
    claim('JAPAN_JV', '楽天と合弁会社Rakuten ASTを設立し、総務省の事業で最大1,480億円（約10億ドル）の補助を受ける予定。'
          '補助金は合弁会社向けで、AST本体の現金ではない。', refs=('S6',))
    b['guide']['section_claim_ids']['sec3'] += ['BLACKLIFT']
    b['guide']['section_claim_ids']['sec4'] += ['JAPAN_JV']
    b['validation_summary']['messages'] = [
        '将来の売上・利益率・倍率・確率・資金調達・株式数は当方仮定で、会社予想や市場予想ではない。',
        '数値はSECの10-Q・8-K原文で確認。2024計画の株式報酬付与分（約5百万株と仮定）とFirefly発行株（12百万株と仮定）は概算。',
        '独立DCF・同業倍率・市場コンセンサス・短期イベント統計は未取得。',
        c['liquidity']]
    b['validation_summary']['warn_count'] = len(b['validation_summary']['messages'])
    for source in b['sources']:
        if source['id'] in PUBLISHERS:
            name, primary = PUBLISHERS[source['id']]
            source.update(publisher=name, is_primary=primary)
        elif source['id'] != 'S5':
            source.update(publisher=c['formal'])
        source['supports_claim_ids'] = [x['id'] for x in b['claims'] if source['id'] in x['source_ids']]
    return b, s


def enrich_factory(c, b):
    def stat(value, label, note):
        return f'<div class="stat"><div class="stat-value">{value}</div><div class="stat-label">{label}</div><div class="stat-note">{note}</div></div>'
    claims = {x['id']: x['statement'] for x in b['claims']}

    def enrich(filename, mapping):
        # Shares are in the hundreds of millions; show 億株 instead of 0.4x十億株.
        mapping = {k: re.sub(r'(\d+\.\d+)十億株', lambda m: f'{float(m.group(1)) * 10:.2f}億株', v) if isinstance(v, str) else v
                   for k, v in mapping.items()}
        if filename == 'company.html':
            mapping['HERO_STATS'] = ''.join([
                stat(shared.usd(c['price']), '評価基準株価', '2026/11/30終値 [S5]'),
                stat('$42.3M', '2026年3Q売上', '7〜9月／米国GAAP [S2]'),
                stat('−$168.7M', '2026年3Q営業損益', '売上−営業費用2.110億 [S2]'),
                stat(f'${c["cash"] / 1e9:.2f}B', '現金・同等物', '9月末／制限現金を除く [S1]')])
            mapping['SEC1_CARDS'] = shared.boxes([(a, t) for a, t in c['products']])
            mapping['SEC4_LABEL'] = '財務・株式'
            mapping['SEC4_TITLE'] = '衛星を増やすための資金と1株の取り分'
            mapping['SEC4_CONTENT'] = shared.boxes([
                ('株式と負債', c['capital']), ('資金の確認', c['liquidity']),
                ('日本の補助金と合弁', claims['JAPAN_JV']), ('その他資産の扱い', c['asset_note'])])
            mapping['SEC3_CONTENT'] += shared.boxes([('自社ロケット計画', claims['BLACKLIFT'])])
            # Replace the generic launch/self-driving glossary item with D2D-specific stages.
            mapping['SEC6_CONTENT'] = mapping['SEC6_CONTENT'].replace(esc('監督付きと無人運行'), esc('試験・サービス開始・課金'))
        if filename == 'valuation.html':
            mapping['METHOD'] = '事業別EV/Sales（SOTP）／資金・増資・転換社債'
            mapping['DEEPDIVE_DETAILS'] += detail('自社ロケットと日本合弁の扱い', esc(claims['BLACKLIFT'] + ' ' + claims['JAPAN_JV']) +
                                                  '<p>Blacklift開発費は資金ブリッジの設備投資に含め、ロケット事業の価値は加算しません。合弁会社の持分価値も加算しません。</p>')
        if filename == 'catalysts.html':
            mapping['REPORT_STATUS'] = '打上げ・商用化・政府事業の3材料を確認'
            mapping['DEPENDENCY_ROWS'] = ('<p>C1（衛星配備）とC2（商用サービス）は同じ商用D2D売上に重なり、C3も同じ衛星網と資金を共有するため、'
                                          '全体は共通SOTPの1群で評価します。個別の価格幅・割合は合算しません。</p>'
                                          '<p>全体逆算は現在の評価株式、価格シナリオは増資後の将来株式を使い、現金・負債条件も変えるため株価帯の位置とは一致しません。</p>')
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
        '# ASTスペースモバイル（ASTS）レポート作成記録\n\n分析基準日 ' + DATE + '。最新決算は2026年3Q（11月9日発表）。基準株価は2026-11-30終値。\n\n'
        + '\n\n'.join(x['id'] + ' ' + x['title'] + '\n' + x['url'] for x in b['sources'])
        + '\n\n再生成: `python scripts/generate_ast_spacemobile_reports.py --materials <report-generation-materials>`\n\n'
        '前提は `data/report-inputs/ast-spacemobile-20261201.json`。Up-C構造のためClass A＋AST LLCユニット（Class B・C相当）を経済株式とし、'
        '非支配持分を別途控除しない。転換社債は基準株価が全シリーズの転換価格を下回るため負債扱い。UBS借入4.2億は同額程度の制限現金で担保されるため両方を除外。'
        '将来の増資価格・株数、売上・倍率・確率は当方仮定。日本の補助金は合弁会社向けで本体現金に加えない。\n', encoding='utf-8')
    print('ASTS cases:', [round(x['price'], 2) for x in b['scenario']['cases']], 'signal:', s['position'], s['zone'])


if __name__ == '__main__':
    main()
