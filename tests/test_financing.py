import unittest
from types import SimpleNamespace as S
from akira.currency import conversion
from akira.financing import estimate,budget
from akira.core import Profile
from akira.diagnostics_ui import explain
class Financing(unittest.TestCase):
    def test_deposit(self):
        m=S();info=S(swap_mode=4,swap_long=-2,swap_short=1)
        fx=conversion(None,"USD",100)
        self.assertEqual(estimate(m,info,1,fx,100,3),10)
        self.assertEqual(estimate(m,info,-1,fx,100,3),0)
        info.swap_mode=5
        with self.assertRaises(ValueError):estimate(m,info,1,fx,100,3)
    def test_manual(self):
        self.assertEqual(budget(None,None,Profile(carry_usd_per_lot_day=2),None,0),6)
    def test_risk_message(self):
        self.assertIn("mínimo: 51.05",explain({"code":"RISK_MIN_VOLUME","authorized":25,"effective":25,"minimum":51.05,"difference":26.05}))
