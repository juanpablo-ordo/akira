import unittest
from types import SimpleNamespace as S
from akira.trade_learning import attribute,metrics


class LearningIntegrity(unittest.TestCase):
    def setUp(self):
        self.intents={"a":{"symbol":"BTCUSDm","frame":"H1","kind":"RUNNER","request":{"price":100},"profile":{"strategy":"RUNNER"}}}
        self.results={"a":{"code":"DEMO_BROKER_ACCEPTED","order":7,"risk":{"risk":10}}}

    def deal(self,ticket,entry,volume,profit,order):
        return S(type=0,position_id=5,entry=entry,magic=502026,symbol="BTCUSDm",order=order,ticket=ticket,time=ticket,volume=volume,price=100,profit=profit,commission=0,swap=0,fee=0)

    def test_zero_negative_and_nan_volume_excluded(self):
        for volume in (0,-1,float('nan')):
            rows,excluded=attribute(self.intents,self.results,[self.deal(1,0,volume,0,7),self.deal(2,1,volume,5,8)],set(),0,(1,),(0,1),502026)
            self.assertEqual(rows,[]);self.assertEqual(excluded["a"],"INVALID_DEAL")

    def test_boolean_original_risk_not_accepted_as_dollar(self):
        self.results["a"]["risk"]["risk"]=True
        rows,excluded=attribute(self.intents,self.results,[self.deal(1,0,1,0,7),self.deal(2,1,1,5,8)],set(),0,(1,),(0,1),502026)
        self.assertEqual(rows,[]);self.assertEqual(excluded["a"],"ORIGINAL_RISK_UNKNOWN")

    def test_nonfinite_metrics_rejected_instead_of_claiming_performance(self):
        for value in (float('nan'),float('inf'),True):
            with self.assertRaises(ValueError):metrics([{"net_r":value,"net":1}])

    def test_small_profit_wins_dont_hide_net_losses(self):
        summary=metrics([{"net_r":v,"net":v} for v in [.1]*9+[-4.78]])
        self.assertEqual(summary["win_rate"],.9)
        self.assertLess(summary["net_r"],0)
        self.assertLess(summary["profit_factor"],1)
