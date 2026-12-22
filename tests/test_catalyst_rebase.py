import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import rebase_catalyst_impacts as rebase  # noqa: E402


class CatalystRebaseTest(unittest.TestCase):
    def test_published_outcomes_start_from_current_price(self):
        for path in sorted((ROOT / 'data/reports').glob('*.json')):
            if path.name.endswith('-content.json'):
                continue
            bundle = json.loads(path.read_text(encoding='utf-8'))
            price = bundle['meta']['price']
            for catalyst in bundle['catalyst_report']['catalysts']:
                labels = {o['label']: o for o in catalyst['outcomes']}
                if not labels['INLINE']['quantifiable']:
                    continue
                name = f'{path.name} {catalyst["id"]}'
                self.assertGreater(labels['SUCCESS']['price_range'][1], price, name)
                self.assertLess(labels['FAILURE']['price_range'][0], price, name)
                self.assertTrue(labels['INLINE']['method_note'].startswith(rebase.MARK), name)

    def test_conversion_is_idempotent(self):
        bundle = json.loads((ROOT / 'data/reports/planet-labs-pl.json').read_text(encoding='utf-8'))
        before = copy.deepcopy(bundle)
        self.assertIsNone(rebase.convert_bundle(bundle))
        self.assertEqual(before, bundle)

    def test_formula(self):
        bundle = {
            'meta': {'price': 10.0, 'currency': 'USD'},
            'scenario': {'cases': [{}, {'price': 8.0, 'diluted_shares': 110.0}, {}]},
            'capital_structure': {'diluted_shares': 100.0},
            'catalyst_report': {'catalysts': [{'outcomes': [{
                'label': 'SUCCESS', 'quantifiable': True, 'price_range': [9.0, 10.0],
                'method_note': 'x', 'quantification_attempts': []}]}]},
        }
        rebase.convert_bundle(bundle)
        outcome = bundle['catalyst_report']['catalysts'][0]['outcomes'][0]
        self.assertAlmostEqual(outcome['price_range'][0], 11.1)
        self.assertAlmostEqual(outcome['price_range'][1], 12.2)
        self.assertEqual(outcome['direction'], 'UP')


if __name__ == '__main__':
    unittest.main()
