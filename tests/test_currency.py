import unittest
from types import SimpleNamespace as S
from akira.currency import conversion
class CurrencyTests(unittest.TestCase):
    def api(self,base,quote,bid,ask,t=100):
        return S(SYMBOL_CALC_MODE_FOREX=0,symbols_get=lambda:[S(currency_base=base,currency_profit=quote,trade_calc_mode=0,name="FXm")],symbol_select=lambda *a:True,symbol_info_tick=lambda _:S(bid=bid,ask=ask,time=t))
    def test_direct(self):
        fx=conversion(self.api("EUR","USD",1.1,1.11),"EUR",100)
        self.assertAlmostEqual(fx.signed(10),11);self.assertAlmostEqual(fx.signed(-10),-11.1)
    def test_inverse(self):
        fx=conversion(self.api("USD","JPY",150,151),"JPY",100)
        self.assertAlmostEqual(fx.loss(150),1)
    def test_stale(self):
        with self.assertRaises(RuntimeError):conversion(self.api("EUR","USD",1.1,1.11,1),"EUR",100)
    def test_no_fx_for_usd(self):
        self.assertEqual(conversion(None,"USD",100).signed(-3),-3)
