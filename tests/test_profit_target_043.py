import unittest
from unittest.mock import Mock

from execution import Gateway
from strategy import Plan


class MonetaryTargetTests(unittest.TestCase):
    def test_small_volume_rounding_and_both_directions(self):
        gateway = Gateway.__new__(Gateway)
        gateway.cfg = {'risk': {'round_turn_commission_per_lot': 7}}
        gateway.profit = Mock(side_effect=lambda symbol, side, volume, entry, price, cache:
                              round(side * (price - entry) * volume, 2))
        for side in (1, -1):
            with self.subTest(side=side):
                plan = Plan('BTCUSDm', 'test', side, 'PENDING', 'LIMIT', 60000,
                            60000-side*150, 60000+side*900, 50, 80, 'test', 1)
                result = gateway.monetary_target(plan, .01, .01, 3, {})
                self.assertEqual(result.sl, plan.sl)
                self.assertEqual(result.profit_target_usd, 3)
                self.assertGreaterEqual(gateway.profit(plan.symbol, side, .01, plan.entry, result.tp, {}), 3.07)
                self.assertLess(gateway.profit(plan.symbol, side, .01, plan.entry, result.tp-side*.01, {}), 3.07)
