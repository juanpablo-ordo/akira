import unittest
from types import SimpleNamespace as S
from akira.core import Profile,Proposal
from akira.position_limits import check_layers
from akira.loss_streak import blocked
from akira.structural_protection import pivot_stop
class LayerTests(unittest.TestCase):
    def test_limits(self):
        p=Proposal("BTCUSDm",1,1,100,90,120,10000,kind="LIMIT",frame="M15")
        o=S(symbol=p.symbol)
        self.assertEqual(check_layers(None,None,p,Profile(),[o],[],{}, {},1)["code"],"PENDING_CAP")
        self.assertEqual(check_layers(S(ACCOUNT_MARGIN_MODE_RETAIL_HEDGING=2),S(margin_mode=0),p,Profile(max_positions=2,max_pending=2),[o],[],{}, {},1)["code"],"NETTING_LAYER_BLOCK")
    def test_streak(self):
        self.assertTrue(blocked({"count":3,"last_close":100,"complete":True},3,6,101))
        self.assertFalse(blocked({"count":3,"last_close":100,"complete":True},3,6,21701))
    def test_pivot(self):
        bars=[S(opened=i,l=v,h=v+4) for i,v in enumerate([110,109,105,109,110])]
        self.assertAlmostEqual(pivot_stop(bars,1,2,100,0),104.7)
        self.assertIsNone(pivot_stop(bars[:4],1,2,100,0))
