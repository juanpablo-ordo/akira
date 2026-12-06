import unittest
from types import SimpleNamespace as S
from akira.account_policy import identity,capital_budget
from akira.demo import DemoGateway
from akira.core import Core
class AccountPolicy(unittest.TestCase):
    def test_detect(self):
        m=S(ACCOUNT_TRADE_MODE_DEMO=0,ACCOUNT_TRADE_MODE_REAL=2)
        for v,k in ((0,"DEMO"),(2,"REAL")):
            a=S(trade_mode=v,currency="USD",login=1,server="Exness")
            self.assertEqual(identity(m,a),(1,"Exness",k))
        with self.assertRaises(RuntimeError):identity(m,S(trade_mode=1,currency="USD"))
    def test_real_capital(self):
        a=S(balance=40,equity=40)
        self.assertAlmostEqual(capital_budget(a,"REAL",0,0),.4)
        self.assertEqual(capital_budget(a,"REAL",1,0),0)
    def test_switch_not_authorized(self):
        a=S(trade_mode=2,currency="USD",login=1,server="s")
        m=S(ACCOUNT_TRADE_MODE_DEMO=0,ACCOUNT_TRADE_MODE_REAL=2,account_info=lambda:a)
        g=DemoGateway(Core(),None,m);g.armed=(1,"s");g.armed_mode="DEMO"
        with self.assertRaises(RuntimeError):g._check(m)
if __name__=="__main__":unittest.main()
