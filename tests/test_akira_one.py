import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
from classic_protection import break_even_stop
from execution import Blocked
from movement import event_scenarios


class AkiraOne(unittest.TestCase):
    def test_break_even_values_worst_fill_on_both_sides(self):
        info=NS(trade_tick_size=.25, point=.01, digits=2, trade_stops_level=5, trade_freeze_level=10)
        gateway=NS(api=NS(symbol_info=lambda s:info), cfg={'risk':{'slippage_spread_fraction':1,
                   'round_turn_commission_per_lot':1}},profit=lambda s,side,v,a,b:side*(b-a)*v)
        for side in (-1,1):
            p=NS(symbol='X',sl=100-side*10,volume=1.,price_open=100.,swap=-2.)
            q=NS(bid=100+side*15,ask=100+side*15+.5,spread=.5)
            row={}
            stop=break_even_stop(gateway,p,row,q,side,p.price_open,2)
            self.assertGreaterEqual(side*(stop-p.price_open)-.5-3,0.)
            self.assertEqual(stop*4,round(stop*4))
            p.sl=stop
            with self.assertRaises(Blocked):
                break_even_stop(gateway,p,row,q,side,p.price_open,2)
    def test_preannouncement_range_is_frozen(self):
        bars=[NS(time=300*i,low=90,high=100) for i in range(12)]
        with patch('scheduled_events.schedule',return_value=[(3600,'FOMC')]):
            self.assertFalse(event_scenarios(bars[:8],3600))
            bars.append(NS(time=3600,low=42,high=157))
            r=event_scenarios(bars,3910)
            self.assertEqual((r['low'],r['high'],r['range_through']),(90,100,3600))
    def test_lab_has_no_execution_gateway(self):
        from studio059.demo import DemoGateway
        with self.assertRaisesRegex(RuntimeError,'motor principal'):
            DemoGateway(None,None)._api()
