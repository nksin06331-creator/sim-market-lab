import base64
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

PUBLIC_ITEM_KEYS = {'id', 'ticker', 'company', 'sector', 'eventType', 'eventDate', 'dateConfidence', 'prediction', 'outcome'}
PRIVATE_WORDS = ['シークレット根拠', 'IV秘密', '推奨案テキスト', 'SNS噂', 'https://private.example']

HEADER = ('候補ID', '最終更新', 'ティッカー', '会社名', '材料の種類', '材料日', '日付確度', 'スコア', '材料の要点',
          '上に動く条件', 'IV', '推奨案の内容', 'SNS未確認情報', '第三者の数字の出典（URL必須）', '推定成功確率',
          '予想の形式（株価／%）', '予想の基準株価（ドル）', '予想の基準日', '成功時の予想株価（ドル）',
          '失敗時の予想株価（ドル）', '成功時の変動', '失敗時の変動', '結果', '実際の変動', '予想株価の幅に入ったか（自動）', '分野')


def row(cid, ticker, result=None):
    return (cid, 46377.8125, ticker, 'Example Co', 'PDUFA', 46378, '確定', 88, 'シークレット根拠', 'シークレット根拠',
            'IV秘密', '推奨案テキスト', 'SNS噂', 'https://private.example', 0.8, '株価', 12.5, 46374, 15.8, 6.95,
            '#ERROR!', '−45%', result, -0.1 if result else None, '入った' if result else None, 'バイオ・医薬')


class PredictionBoardTest(unittest.TestCase):
    def build_via_sheets(self, values):
        payload = json.dumps({'values': [list(v) for v in values]}).encode()
        with mock.patch.object(bp, '_access_token', return_value='t'), \
                mock.patch.object(bp.urllib.request, 'urlopen', return_value=io.BytesIO(payload)):
            return bp.build(bp.read_sheets('sheet', {}))

    def test_only_whitelisted_fields_are_published(self):
        data = self.build_via_sheets([HEADER, row('MLYS-1', 'MLYS'), row('TEST-1', 'TEST'), row('VNDA-1', 'VNDA', '失敗')])
        self.assertEqual([i['ticker'] for i in data['items']], ['MLYS', 'VNDA'])
        dumped = json.dumps(data, ensure_ascii=False)
        for word in PRIVATE_WORDS:
            self.assertNotIn(word, dumped)
        for item in data['items']:
            self.assertEqual(set(item), PUBLIC_ITEM_KEYS)

    def test_sheet_values_are_converted(self):
        data = self.build_via_sheets([HEADER, row('VNDA-1', 'VNDA', '失敗')])
        item = data['items'][0]
        self.assertEqual(item['eventDate'], '2026-12-22')
        self.assertEqual(item['prediction']['baseDate'], '2026-12-18')
        self.assertIsNone(item['prediction']['success']['pct'])  # error cell dropped
        self.assertEqual(item['prediction']['failure']['pct'], -0.45)
        self.assertEqual(item['outcome']['inRange'], True)
        self.assertEqual(data['sheetUpdatedAt'], '2026-12-21T19:30:00+09:00')

    def test_published_file_has_only_whitelisted_fields(self):
        data = json.loads((ROOT / 'data/predictions.json').read_text(encoding='utf-8'))
        self.assertEqual(set(data), {'generatedAt', 'sheetUpdatedAt', 'items'})
        for item in data['items']:
            self.assertEqual(set(item), PUBLIC_ITEM_KEYS)
            self.assertNotIn('TEST', item['ticker'].upper())

    def test_jwt_signature_verifies(self):
        with tempfile.TemporaryDirectory() as tmp:
            key = Path(tmp) / 'k.pem'
            pub = Path(tmp) / 'p.pem'
            subprocess.run(['openssl', 'genpkey', '-algorithm', 'RSA', '-out', key, '-pkeyopt', 'rsa_keygen_bits:2048'], check=True, capture_output=True)
            subprocess.run(['openssl', 'pkey', '-in', key, '-pubout', '-out', pub], check=True, capture_output=True)
            sent = {}

            def fake_urlopen(req, timeout=0):
                sent['body'] = req.data.decode()
                return io.BytesIO(b'{"access_token": "abc"}')

            with mock.patch.object(bp.urllib.request, 'urlopen', side_effect=fake_urlopen):
                token = bp._access_token({'client_email': 'svc@example.iam.gserviceaccount.com', 'private_key': key.read_text()})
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


if __name__ == '__main__':
    unittest.main()
