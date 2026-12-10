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

    def test_calendar_and_fixed_public_topics(self):
        from scheduled_events import schedule
        when = schedule()[0][0]
        self.assertIn('ambos lados',event_message(when-60))
        self.assertIn('posterior',event_message(when+31*60))
        self.assertEqual(headline_topic('noticias de BTC y la Fed hoy, cuenta 123'), 'bitcoin OR "Federal Reserve"')
