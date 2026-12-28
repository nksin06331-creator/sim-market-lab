"""Checks for the public prediction board (scripts/build_predictions.py, data/predictions.json).

Only prediction outputs and outcomes may be published. Reasoning, scores, conditions,
implied volatility, option plans, SNS signals, budgets, holdings and sources must stay out.
Both input paths are covered: the Google Sheets API (--sheets) and a manual xlsx export.
"""

import base64
import datetime as dt
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import build_predictions as bp  # noqa: E402

try:
    import openpyxl  # only needed for the xlsx path
except ImportError:
    openpyxl = None

TOP_KEYS = {'generatedAt', 'sheetUpdatedAt', 'items'}
ITEM_KEYS = {'id', 'ticker', 'company', 'sector', 'eventType', 'eventDate', 'dateConfidence', 'prediction', 'outcome'}
PREDICTION_KEYS = {'format', 'probability', 'basePrice', 'baseDate', 'success', 'failure'}
SIDE_KEYS = {'pct', 'low', 'high'}
PRICE_SIDE_KEYS = {'price', 'priceLow', 'priceHigh'}
OUTCOME_KEYS = {'result', 'announcedOn', 'closeBefore', 'closeAfter', 'move', 'inRange'}
PRIVATE_WORDS = ['シークレット根拠', 'IV秘密', '推奨案テキスト', 'SNS噂', 'https://private.example',
                 '予算メモ', '保有メモ', '反省メモ']

HEADER = ('候補ID', '最終更新', 'ティッカー', '会社名', '材料の種類', '材料日', '日付確度', 'スコア', '材料の要点',
          '上に動く条件', 'IV', '推奨案の内容', 'SNS未確認情報', '第三者の数字の出典（URL必須）', '予算', '保有',
          '反省', '推定成功確率', '予想の形式（株価／%）', '予想の基準株価（ドル）', '予想の基準日',
          '成功時の予想株価（ドル）', '失敗時の予想株価（ドル）', '成功時の変動', '失敗時の変動', '結果',
          '実際の変動', '予想株価の幅に入ったか（自動）', '分野')


def row(cid, ticker, result=None, fmt='株価', when=dt.datetime):
    """A sheet row. `when` builds date cells: datetimes for xlsx, serial numbers for the Sheets API."""
    return (cid, when(2026, 12, 21, 19, 30), ticker, 'Example Co', 'PDUFA', when(2026, 12, 22), '確定', 88,
            'シークレット根拠', 'シークレット根拠', 'IV秘密', '推奨案テキスト', 'SNS噂', 'https://private.example',
            '予算メモ', '保有メモ', '反省メモ', 0.8, fmt, 12.5, when(2026, 12, 18), 15.8, 6.95, '#ERROR!', '−45%',
            result, -0.1 if result else None, '入った' if result else None, 'バイオ・医薬')


def serial(*args):
    return (dt.datetime(*args) - bp.SHEETS_EPOCH).total_seconds() / 86400


def check_item_shape(test, item):
    test.assertEqual(set(item), ITEM_KEYS)
    pred = item['prediction']
    test.assertEqual(set(pred), PREDICTION_KEYS)
    extra = PRICE_SIDE_KEYS if pred['format'] == 'price' else set()
    test.assertEqual(set(pred['success']), SIDE_KEYS | extra)
    test.assertEqual(set(pred['failure']), SIDE_KEYS | extra)
    if item['outcome'] is not None:
        test.assertEqual(set(item['outcome']), OUTCOME_KEYS)


class BoardChecks:
    """Shared checks; subclasses supply build(rows) for one input path and `when` for date cells."""

    when = staticmethod(dt.datetime)

    def r(self, *args, **kwargs):
        return row(*args, when=self.when, **kwargs)

    def test_only_whitelisted_fields_are_published(self):
        data = self.build([HEADER, self.r('MLYS-1', 'MLYS'), self.r('TEST-1', 'TEST'),
                           self.r('VNDA-1', 'VNDA', '失敗'), self.r('ABCD-1', 'ABCD', fmt='%')])
        self.assertEqual(set(data), TOP_KEYS)
        self.assertEqual(sorted(i['ticker'] for i in data['items']), ['ABCD', 'MLYS', 'VNDA'])
        dumped = json.dumps(data, ensure_ascii=False)
        for word in PRIVATE_WORDS:
            self.assertNotIn(word, dumped)
        for item in data['items']:
            check_item_shape(self, item)

    def test_sheet_values_are_converted(self):
        data = self.build([HEADER, self.r('VNDA-1', 'VNDA', '失敗')])
        item = data['items'][0]
        self.assertEqual(item['eventDate'], '2026-12-22')
        self.assertEqual(item['prediction']['format'], 'price')
        self.assertEqual(item['prediction']['baseDate'], '2026-12-18')
        self.assertIsNone(item['prediction']['success']['pct'])  # error cell dropped
        self.assertEqual(item['prediction']['failure']['pct'], -0.45)
        self.assertEqual(item['prediction']['success']['price'], 15.8)
        self.assertEqual(item['outcome']['result'], '失敗')
        self.assertEqual(item['outcome']['inRange'], True)
        self.assertEqual(data['sheetUpdatedAt'], '2026-12-21T19:30:00+09:00')

    def test_rows_without_result_have_no_outcome(self):
        data = self.build([HEADER, self.r('MLYS-1', 'MLYS')])
        self.assertIsNone(data['items'][0]['outcome'])

    def test_unexpected_header_is_rejected(self):
        with self.assertRaises(ValueError):
            self.build([('A', 'B', 'C'), ('1', '2', '3')])


class SheetsApiTest(BoardChecks, unittest.TestCase):
    when = staticmethod(serial)

    def build(self, rows):
        payload = json.dumps({'values': [list(v) for v in rows]}).encode()
        with mock.patch.object(bp, '_access_token', return_value='t'), \
                mock.patch.object(bp.urllib.request, 'urlopen', return_value=io.BytesIO(payload)):
            return bp.build(bp.read_sheets('sheet', {}))

    def test_jwt_signature_verifies(self):
        with tempfile.TemporaryDirectory() as tmp:
            key = Path(tmp) / 'k.pem'
            pub = Path(tmp) / 'p.pem'
            subprocess.run(['openssl', 'genpkey', '-algorithm', 'RSA', '-out', key, '-pkeyopt', 'rsa_keygen_bits:2048'],
                           check=True, capture_output=True)
            subprocess.run(['openssl', 'pkey', '-in', key, '-pubout', '-out', pub], check=True, capture_output=True)
            sent = {}

            def fake_urlopen(req, timeout=0):
                sent['body'] = req.data.decode()
                return io.BytesIO(b'{"access_token": "abc"}')

            with mock.patch.object(bp.urllib.request, 'urlopen', side_effect=fake_urlopen):
                token = bp._access_token({'client_email': 'svc@example.iam.gserviceaccount.com',
                                          'private_key': key.read_text()})
            self.assertEqual(token, 'abc')
            assertion = bp.urllib.parse.parse_qs(sent['body'])['assertion'][0]
            head, claims, sig = assertion.split('.')
            sig_file = Path(tmp) / 's.bin'
            sig_file.write_bytes(base64.urlsafe_b64decode(sig + '=' * (-len(sig) % 4)))
            verify = subprocess.run(['openssl', 'dgst', '-sha256', '-verify', pub, '-signature', sig_file],
                                    input=f'{head}.{claims}'.encode(), capture_output=True)
            self.assertEqual(verify.returncode, 0, verify.stdout + verify.stderr)
            scope = json.loads(base64.urlsafe_b64decode(claims + '=' * (-len(claims) % 4)))['scope']
            self.assertTrue(scope.endswith('spreadsheets.readonly'))


@unittest.skipIf(openpyxl is None, 'openpyxl is not installed')
class XlsxExportTest(BoardChecks, unittest.TestCase):
    def build(self, rows):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'board.xlsx'
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = '候補'
            for r in rows:
                ws.append(list(r))
            wb.save(path)
            return bp.build(bp.read_xlsx(path))


class PublishedFileTest(unittest.TestCase):
    def test_published_file_has_only_whitelisted_fields(self):
        path = ROOT / 'data/predictions.json'
        if not path.exists():
            self.skipTest('the prediction board is not published')
        data = json.loads(path.read_text(encoding='utf-8'))
        self.assertEqual(set(data), TOP_KEYS)
        for item in data['items']:
            check_item_shape(self, item)
            self.assertNotIn('TEST', item['ticker'].upper())
            self.assertFalse(item['id'].upper().startswith('TEST'))


if __name__ == '__main__':
    unittest.main()
