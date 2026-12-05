"""Checks for the homepage money-flow estimates (scripts/update_market_flows.py)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import update_market_flows as flows  # noqa: E402


def series(last_day: int, count: int = 40):
    return [
        {"date": f"2026-11-{day:02d}" if day <= 30 else f"2026-12-{day - 30:02d}", "buy": 70.0, "sell": 30.0, "value": 100.0}
        for day in range(last_day - count + 1, last_day + 1)
    ]


class MarketFlowTests(unittest.TestCase):
    def test_daily_flows_uses_close_location(self):
        out = flows.daily_flows([
            {"date": "d0", "high": 11.0, "low": 9.0, "close": 10.0, "volume": 100.0},
            {"date": "d1", "high": 11.0, "low": 9.0, "close": 10.5, "volume": 100.0},
        ])
        self.assertEqual(len(out), 1)
        self.assertAlmostEqual(out[0]["buy"], 787.5)
        self.assertAlmostEqual(out[0]["sell"], 262.5)

    def test_daily_flows_counts_gap_down_as_selling(self):
        # Gapped down from 20 to a 9-11 range and closed near the high: still mostly selling.
        out = flows.daily_flows([
            {"date": "d0", "high": 20.0, "low": 19.0, "close": 20.0, "volume": 100.0},
            {"date": "d1", "high": 11.0, "low": 9.0, "close": 10.8, "volume": 100.0},
        ])
        self.assertLess(out[0]["buy"], out[0]["sell"])

    def test_combine_flows_sums_common_dates(self):
        a = [{"date": "d1", "buy": 1.0, "sell": 2.0, "value": 3.0}, {"date": "d2", "buy": 1.0, "sell": 1.0, "value": 2.0}]
        b = [{"date": "d2", "buy": 4.0, "sell": 0.0, "value": 4.0}]
        self.assertEqual(flows.combine_flows([a, b]), [{"date": "d2", "buy": 5.0, "sell": 1.0, "value": 6.0}])

    def test_combine_flows_equal_weight_stops_one_stock_dominating(self):
        big = [{"date": "d1", "buy": 900.0, "sell": 100.0, "value": 1000.0}]
        small = [{"date": "d1", "buy": 20.0, "sell": 80.0, "value": 100.0}]
        raw = flows.combine_flows([big, small])[0]
        equal = flows.combine_flows([big, small], equal_weight=True)[0]
        self.assertAlmostEqual(raw["value"], equal["value"])  # basket size kept
        self.assertGreater((raw["buy"] - raw["sell"]) / raw["value"], 0.6)
        self.assertAlmostEqual((equal["buy"] - equal["sell"]) / equal["value"], (0.8 - 0.6) / 2)

    def test_parse_jpx_status_sums_markets_and_skips_midday(self):
        text = '{"Stocks":{"MarketPrime":{"turnover":"8,704,012"},"MarketStandard":{"turnover":"165,186"},"MarketGrowth":{"turnover":"137,544"}}}'
        day = flows.parse_jpx_status(text, "202612021815")
        self.assertEqual(day["date"], "2026-12-02")
        self.assertAlmostEqual(day["value"], (8704012 + 165186 + 137544) * 1e6)
        self.assertIsNone(flows.parse_jpx_status(text, "202612031200"))

    def test_flow_percentile_ranks_latest_window(self):
        days = [{"date": str(i), "buy": 40.0, "sell": 60.0, "value": 100.0} for i in range(60)]
        days += [{"date": f"r{i}", "buy": 90.0, "sell": 10.0, "value": 100.0} for i in range(5)]
        self.assertEqual(flows.flow_percentile(days), 1.0)

    def test_volume_surge(self):
        series = [{"date": str(i), "buy": 0.0, "sell": 0.0, "value": 100.0} for i in range(60)]
        series += [{"date": f"r{i}", "buy": 0.0, "sell": 0.0, "value": 200.0} for i in range(5)]
        self.assertEqual(flows.volume_surge(series), 2.0)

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
        results = [({"symbol": "A"}, series(32)), ({"symbol": "B"}, series(32)), ({"symbol": "C"}, series(33)), ({"symbol": "D"}, series(31))]
        aligned = flows.align_theme_dates(results, errors)
        self.assertEqual([spec["symbol"] for spec, _ in aligned], ["A", "B", "C"])
        self.assertTrue(all(f[-1]["date"] == "2026-12-02" for _, f in aligned))
        self.assertIn("D", errors)

    def test_trend_labels(self):
        self.assertEqual(flows.trend_label(0.3, -0.2, 0.2), "new")
        self.assertEqual(flows.trend_label(0.4, 0.1, 0.2), "accelerating")
        self.assertEqual(flows.trend_label(-0.2, 0.1, -0.3), "reversing")
        self.assertEqual(flows.trend_label(0.2, 0.1, -0.2), "fading")
        self.assertEqual(flows.trend_label(0.2, 0.1, 0.0), "steady")


if __name__ == "__main__":
    unittest.main()
