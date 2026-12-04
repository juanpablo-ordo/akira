import unittest
from unittest.mock import Mock
from types import SimpleNamespace

from execution import Gateway, Blocked, OWN_PENDING
from position_manager import PositionManager
from strategy import Plan
from tests.fixtures import PendingCase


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


class MonetaryTargetProtectionTests(PendingCase, unittest.TestCase):
    def test_rejected_half_target_does_not_disable_normal_protection(self):
        for side in (1, -1):
            with self.subTest(side=side):
                p = self.api.add_position('BTCUSDm', side=0 if side == 1 else 1,
                    entry=60000, sl=60000-side*100, tp=60000+side*1000,
                    magic=OWN_PENDING)
                self.g.register_position(p, {'side':side, 'sl':p.sl, 'tp':p.tp,
                    'lane':'PENDING', 'profit_target_usd':3})
                self.cfg['management'].update(minimum_hold_seconds=0, modify_seconds=0,
                    breakeven_at_r=.95, trail_at_r=100)
                self.api.set_quote(p.symbol, 60000+side*250, spread=1, fill=False)
                original = self.g.update_stop
                calls = []
                def update(position, sl, **kwargs):
                    calls.append(sl)
                    if len(calls)==1:
                        raise Blocked('restricción temporal del bróker')
                    return original(position, sl, **kwargs)
                self.g.update_stop = update
                PositionManager(self.g, SimpleNamespace(caches={})).step(self.g.snapshot())
                self.assertEqual(len(calls), 2)
                self.assertGreater(side*(p.sl-p.price_open), 0)
                row = self.g.journal.data['positions'][str(p.ticket)]
                self.assertIn('restricción temporal', row['target_breakeven_attempt']['reason'])
                self.g.reconcile(self.g.snapshot())
                self.api.positions.remove(p)
                self.g.update_stop = original
