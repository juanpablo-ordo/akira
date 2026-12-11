import unittest
from types import SimpleNamespace
from strategy import Bar
from movement import movement, movement_pending, event_message
from classic_research import inspect_symbol, headline_topic


def history(center=50000., unit=100.):
    return [Bar(i*300, center, center+unit, center-unit, center, 10) for i in range(14)]


class ClassicImpulse(unittest.TestCase):
    def test_prepare_both_sides_and_only_confirm_on_close(self):
        rows = history()
        now = rows[-1].time+300
        before = movement(rows, now)
        self.assertEqual((before.side,before.high,before.low),(0,50100,49900))
        for side in (-1, 1):
            close = 50000+3000*side
            rows[-1] = Bar(3900,50000,max(close,50000)+10,min(close,50000)-10,close,30)
            self.assertIsNone(movement(rows,now-1))
            self.assertEqual(movement(rows,now).side,side)
            self.assertIsNone(movement(rows,now+300))
            m5 = SimpleNamespace(bars=tuple(rows),atr=400.,highs=[],lows=[])
            m1 = SimpleNamespace(bars=[Bar(now-60,close,close,close,close)],atr=100.)
            orders = movement_pending({'M1':m1,'M5':m5})
            self.assertEqual([(p.kind,p.side) for p in orders],[('LIMIT',side)])
            self.assertGreater(side*(orders[0].level-orders[0].stop),0)

    def test_wick_gap_and_other_currency(self):
        rows=history(1.,.001)
        rows[-1]=Bar(3900,1.,1.02,.99,1.0001)
        self.assertEqual(movement(rows,4200).side,0)
        self.assertIsNone(movement(rows[:-5]+rows[-4:],4200))
        self.assertFalse(inspect_symbol(None,'bad/symbol',4200)['ok'])

    def test_fx_contract_and_config_round_trip(self):
        from settings import DEFAULT, load_config
        from copy import deepcopy
        from fx_markets import confirm_contract
        from risk_limits import instrument_order_cap
        draft=deepcopy(DEFAULT)
        sym='EURUSDm'
        draft['symbols'][sym]=True
        with self.assertRaises(ValueError):
            load_config(draft)
        draft['instrument_risk'][sym]={'risk_mode':'money','risk_value':.75}
        cfg=load_config(load_config(draft))
        self.assertEqual(instrument_order_cap(cfg,sym,100,10),.75)
        info=SimpleNamespace(currency_base='EUR', currency_profit='USD',trade_mode=4,
            point=.00001,trade_tick_size=.00001,trade_contract_size=100000,volume_min=.01,volume_step=.01)
        self.assertTrue(confirm_contract(info,sym))
        self.assertFalse(confirm_contract(info,'USDJPYm'))
        info.volume_step=0
        self.assertFalse(confirm_contract(info,sym))
        self.assertFalse(cfg['strategy']['studio_signals'])

    def test_calendar_and_fixed_public_topics(self):
        from scheduled_events import schedule
        from scheduled_events import MEETINGS
        self.assertIn((11,17), MEETINGS[2027])
        self.assertNotIn((10,27), MEETINGS[2027])
        self.assertNotIn((12,8), MEETINGS[2027])
        when = schedule()[0][0]
        self.assertIn('ambos lados',event_message(when-60))
        self.assertIn('posterior',event_message(when+31*60))
        self.assertEqual(headline_topic('noticias de BTC y la Fed hoy, cuenta 123'), 'bitcoin OR "Federal Reserve"')

from tests.fixtures import PendingCase

class ForexGateway(PendingCase, unittest.TestCase):
    def test_broker_validated_fx_pending_and_money_limit(self):
        from copy import copy
        from dataclasses import replace
        from execution import Blocked
        from settings import load_config
        symbol = 'EURUSDm'
        info = copy(self.api.infos['BTCUSDm'])
        info.point=info.trade_tick_size=.00001
        info.currency_base='EUR';info.currency_profit='USD';info.trade_contract_size=100000
        self.api.infos[symbol]=info
        self.api.set_quote(symbol,1.1,.00002,fill=False)
        self.cfg['symbols'][symbol]=True
        self.cfg['instrument_risk'][symbol]={'risk_mode':'money','risk_value':.05}
        self.cfg.update(load_config(self.cfg))
        self.api.order_calc_profit=lambda side,sym,lots,entry,exit: (exit-entry)*(1 if side==0 else -1)*lots*100000
        p=replace(self.plan('BTCUSDm'),symbol=symbol,entry=1.098,sl=1.097,tp=1.101,atr=.0005,horizon_atr=.001)
        with self.assertRaises(Blocked):self.g.send_immediate_plan(p)
        self.assertEqual(self.api.sent,[])
        self.cfg['instrument_risk'][symbol]['risk_value']=2
        self.g.send_immediate_plan(p)
        self.assertEqual(self.api.sent[-1]['symbol'],symbol)
