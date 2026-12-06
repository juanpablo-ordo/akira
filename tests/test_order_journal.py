import tempfile,unittest
from types import SimpleNamespace as S
from akira.store import Store
from akira.order_journal import audit,reconcile
class Journal(unittest.TestCase):
    def test_restart_does_not_forget_unknown(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d);s.event("demo_intent",{"id":"x","account":[1,"demo"],"symbol":"BTCUSDm","request":{"comment":"AKx"}})
            s=Store(d)
            m=S(orders_get=lambda:[],positions_get=lambda:[],history_orders_get=lambda *a:[],history_deals_get=lambda *a:[])
            self.assertEqual(reconcile(m,s,(1,"demo"),502026)["unresolved"],["x"])
            m.history_orders_get=lambda *a:[S(ticket=9,magic=502026,symbol="BTCUSDm",comment="AKx",state=1)]
            self.assertEqual(reconcile(m,s,(1,"demo"),502026)["code"],"RECONCILED")
            self.assertEqual(audit(s,(1,"demo"))[1]["x"]["order"],9)
    def test_account_isolation(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d);s.event("demo_intent",{"id":"x","account":[1,"demo"],"symbol":"BTCUSDm","request":{}})
            self.assertEqual(audit(s,(2,"demo"))[0],{})
if __name__=="__main__":unittest.main()
