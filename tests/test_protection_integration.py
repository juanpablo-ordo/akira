"""Simulated independent protection without MT5, model, or money."""
import unittest,time,tempfile
from types import SimpleNamespace as S
from unittest.mock import patch
from akira.store import Store
from akira.core import Core,Profile
from akira.demo import DemoGateway,MAGIC
from akira.protection import manage
from akira.order_journal import audit
from test_gateway_integration import Broker

class ProtectionBroker(Broker):
    TRADE_ACTION_SLTP=6
    TIMEFRAME_M30=30
    def copy_rates_from_pos(self,*args):
        now=time.time();return [{"time":int(now-1800*i),"open":119.,"high":121.,"low":118.,"close":120.,"tick_volume":100.} for i in range(100,0,-1)]
    TRADE_RETCODE_INVALID_STOPS=10016
    def positions_get(self,ticket=None):
        return tuple(p for p in self.positions if ticket is None or p.ticket==ticket)
    def history_deals_get(self,*args,**kwargs):
        if "position" in kwargs:return (S(entry=0,order=41,volume=.01,commission=-.02,fee=0),)
        return ()
    def symbol_info_tick(self,s):return S(bid=120.,ask=120.01,time=time.time())
    def order_send(self,req):
        self.sent.append(req.copy())
        if self.next_result=="unknown":return None
        if self.next_result=="reject":return S(retcode=self.TRADE_RETCODE_INVALID_STOPS,order=0,deal=0)
        return S(retcode=self.TRADE_RETCODE_DONE,order=0,deal=0)

class ProtectionIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.store=Store(self.tmp.name);self.b=ProtectionBroker();self.core=Core()
        self.g=DemoGateway(self.core,self.store,self.b);self.g.arm((123,"FAKE","DEMO"))
        now=time.time()
        self.b.positions=[S(symbol="BTCUSDm",magic=MAGIC,comment="AKown",ticket=42,identifier=42,type=0,volume=.01,price_open=100.,sl=90.,tp=150.,time=now-4000,swap=0.)]
        self.store.event("demo_intent",{"id":"own","account":[123,"FAKE"],"symbol":"BTCUSDm","request":{"symbol":"BTCUSDm","comment":"AKown","sl":90.,"tp":150.},"frame":"M30","kind":"RUNNER","profile":vars(Profile()),"slip_points":1})
        self.store.event("demo_result",{"id":"own","account":[123,"FAKE"],"code":"DEMO_BROKER_ACCEPTED","order":41,"deal":43})
        self.snap={"account_id":[123,"FAKE","DEMO"],"currency":"USD","symbols":{"BTCUSDm":{"frame":"M30","bars":[S(opened=now-1800*i,c=120.) for i in range(50,0,-1)]}}}
    def run_manage(self):
        with patch("akira.protection.extra",return_value={"closed_at":time.time()-1,"atr14":2.}):
            return manage(self.g,self.snap)
    def test_unknown_gold_does_not_stop_confirmed_bitcoin(self):
        self.store.event("demo_intent",{"id":"unknown","account":[123,"FAKE"],"symbol":"XAUUSDm","request":{"symbol":"XAUUSDm","comment":"AKunknown"}})
        self.g.uncertain=True;self.g.invalidate_entries()
        rows=self.run_manage()
        self.assertEqual(rows[-1]["code"],"PROTECTION_ACCEPTED")
        self.assertTrue(self.g.uncertain);self.assertTrue(self.g.authorization.is_set())
        self.assertEqual(self.b.sent[0]["position"],42);self.assertGreater(self.b.sent[0]["sl"],100)
        self.assertEqual(self.b.sent[0]["tp"],150)
    def test_definitive_sl_rejection_not_unknown(self):
        self.b.next_result="reject"
        self.assertEqual(self.run_manage()[-1]["code"],"PROTECTION_REJECTED")
        self.assertFalse(self.g.uncertain);self.assertFalse(audit(self.store,(123,"FAKE"))[2])
    def test_unknown_sl_blocks_new_entries(self):
        self.b.next_result="unknown"
        self.assertEqual(self.run_manage()[-1]["code"],"PROTECTION_UNKNOWN")
        self.assertTrue(self.g.uncertain);self.assertTrue(self.g.authorization.is_set())
        self.assertTrue(audit(self.store,(123,"FAKE"))[2])

    def test_protection_without_market_snapshot(self):
        self.snap={}
        self.assertEqual(self.run_manage()[-1]["code"],"PROTECTION_ACCEPTED")
        self.assertGreater(self.b.sent[0]["sl"],100)
