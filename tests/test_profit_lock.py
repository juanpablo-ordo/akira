import unittest
from akira.profit_lock import net_at,verified_stop
from akira.currency import Conversion
class ProfitLock(unittest.TestCase):
    def test_buy_includes_slip_and_cost(self):
        fx=Conversion("USD",1,1,"USD",0)
        net=lambda s:net_at(lambda x:(x-100)*10,fx,s,1,.2,2)
        stop=verified_stop(100.1,90,110,1,.1,1,.2,2,2.9,net)
        self.assertEqual(stop,100.7);self.assertGreaterEqual(net(stop),2.9)
    def test_sell(self):
        fx=Conversion("USD",1,1,"USD",0)
        net=lambda s:net_at(lambda x:(100-x)*10,fx,s,-1,.2,2)
        stop=verified_stop(99.9,110,90,-1,.1,1,.2,2,2.9,net)
        self.assertEqual(stop,99.3);self.assertGreaterEqual(net(stop),2.9)
    def test_not_enough_space(self):
        self.assertIsNone(verified_stop(100,90,101,1,.1,1,.2,4,2,lambda s:s-100))
    def test_never_loosen(self):
        self.assertIsNone(verified_stop(102,104,110,1,.1,1,.2,2,1,lambda s:s-100))
    def test_missing_profit(self):
        self.assertIsNone(verified_stop(102,90,110,1,.1,1,.2,2,1,lambda _:None))
