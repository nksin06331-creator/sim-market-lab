"""Checks for the homepage money-flow estimates (scripts/update_market_flows.py)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import update_market_flows as flows  # noqa: E402


def bars(last_day: int, count: int = 40):
    return [
        {"date": f"2026-11-{day:02d}" if day <= 30 else f"2026-12-{day - 30:02d}", "high": 11.0, "low": 9.0, "close": 10.5, "volume": 100.0}
        for day in range(last_day - count + 1, last_day + 1)
    ]


class MarketFlowTests(unittest.TestCase):
    def test_split_flow_uses_close_location(self):
        buy, sell = flows.split_flow({"high": 11.0, "low": 9.0, "close": 10.5, "volume": 100.0})
        self.assertAlmostEqual(buy, 787.5)
        self.assertAlmostEqual(sell, 262.5)

    def test_inflow_share_ignores_outflow_and_sums_to_100(self):
        themes = [{"net5d": 300}, {"net5d": 100}, {"net5d": -50}]
        flows.inflow_share(themes, "net5d", "share")
        self.assertEqual([t["share"] for t in themes], [75.0, 25.0, 0.0])

    def test_inflow_share_all_outflow_gives_zero(self):
        themes = [{"net5d": -1}, {"net5d": -2}]
        flows.inflow_share(themes, "net5d", "share")
        self.assertEqual([t["share"] for t in themes], [0.0, 0.0])

    def test_align_theme_dates_trims_and_drops_laggards(self):
        errors = {}
        results = [({"symbol": "A"}, bars(32)), ({"symbol": "B"}, bars(32)), ({"symbol": "C"}, bars(33)), ({"symbol": "D"}, bars(31))]
        aligned = flows.align_theme_dates(results, errors)
        self.assertEqual([spec["symbol"] for spec, _ in aligned], ["A", "B", "C"])
        self.assertTrue(all(b[-1]["date"] == "2026-12-02" for _, b in aligned))
        self.assertIn("D", errors)

    def test_trend_labels(self):
        self.assertEqual(flows.trend_label(0.3, -0.2, 0.2), "new")
        self.assertEqual(flows.trend_label(0.4, 0.1, 0.2), "accelerating")
        self.assertEqual(flows.trend_label(-0.2, 0.1, -0.3), "reversing")
        self.assertEqual(flows.trend_label(0.2, 0.1, -0.2), "fading")
        self.assertEqual(flows.trend_label(0.2, 0.1, 0.0), "steady")


if __name__ == "__main__":
    unittest.main()
