import unittest,tempfile
from types import SimpleNamespace as S
from dataclasses import replace
from akira.broker_result import classify
from akira.core import Core,Proposal,Review
from akira.order_journal import audit
from akira.store import Store
class ReleaseRisk(unittest.TestCase):
    def test_rejections(self):
        api=S(TRADE_RETCODE_NO_MONEY=10019,TRADE_RETCODE_DONE=10009,TRADE_RETCODE_TIMEOUT=10012)
        self.assertEqual(classify(api,S(retcode=10019,order=0,deal=0)),"REJECTED")
        self.assertEqual(classify(api,S(retcode=10019,order=42,deal=0)),"UNKNOWN")
        self.assertEqual(classify(api,S(retcode=10012,order=0,deal=0)),"UNKNOWN")
        self.assertEqual(classify(api,S(retcode=10009,order=0,deal=0)),"UNKNOWN")
    def test_rejection_persisted(self):
        with tempfile.TemporaryDirectory() as root:
            s=Store(root);s.event("demo_intent",{"id":"i","account":[1,"a"]});s.event("demo_result",{"id":"i","account":[1,"a"],"code":"BROKER_REJECTED","order":0,"deal":0})
            self.assertIn("i",audit(Store(root),(1,"a"))[1])
    def test_independent_symbol_loss(self):
        c=Core(global_risk=25);p,rev=c.profile("XAUUSDm");c.apply("XAUUSDm",replace(p,symbol_daily_loss=5),rev)
        def reserve(symbol,loss):
            _,rev=c.profile(symbol);q=Proposal(symbol,rev,1,100,90,120,10000);r=Review(q.id,symbol,rev,"approve",9999,("bar",))
            return c.reserve(q,1,r,{"bar"},lambda v:100*v,lambda v:200*v,.01,.01,1,100,symbol_loss=loss)
        self.assertEqual(reserve("XAUUSDm",5)["code"],"SYMBOL_DAILY_LOSS_LIMIT")
        self.assertEqual(reserve("BTCUSDm",0)["code"],"SIM_RESERVED")
if __name__=="__main__":unittest.main()
