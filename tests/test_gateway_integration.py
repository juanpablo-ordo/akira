"""Offline MT5 contract exercise: fake broker only, no import of MetaTrader5."""
import unittest,tempfile,time
from dataclasses import replace
from types import SimpleNamespace as S
from akira.core import Core,Proposal,Review
from akira.demo import DemoGateway,MAGIC
from akira.store import Store
class Broker:
    ACCOUNT_TRADE_MODE_DEMO=0;ACCOUNT_TRADE_MODE_REAL=2;ACCOUNT_MARGIN_MODE_RETAIL_HEDGING=2
    ORDER_TYPE_BUY=0;ORDER_TYPE_SELL=1;ORDER_TYPE_BUY_LIMIT=2;ORDER_TYPE_SELL_LIMIT=3;ORDER_TYPE_BUY_STOP=4;ORDER_TYPE_SELL_STOP=5
    POSITION_TYPE_BUY=0;POSITION_TYPE_SELL=1
    DEAL_TYPE_BUY=0;DEAL_TYPE_SELL=1;DEAL_ENTRY_IN=0;DEAL_ENTRY_OUT=1;DEAL_ENTRY_INOUT=2;DEAL_ENTRY_OUT_BY=3
    TRADE_ACTION_DEAL=1;TRADE_ACTION_PENDING=5;ORDER_FILLING_IOC=1;ORDER_FILLING_FOK=0;ORDER_FILLING_RETURN=2
    ORDER_TIME_GTC=0;ORDER_TIME_SPECIFIED=2;TRADE_RETCODE_PLACED=10008;TRADE_RETCODE_DONE=10009;TRADE_RETCODE_NO_MONEY=10019
    def __init__(self):
        self.orders=[];self.positions=[];self.sent=[];self.next_result="accept"
        self.a=S(login=123,server="FAKE",trade_mode=0,currency="USD",balance=1000.,equity=1000.,margin=0.,margin_free=1000.,margin_mode=2,trade_allowed=True,trade_expert=True)
    def initialize(self,**kwargs):return True
    def shutdown(self):pass
    def account_info(self):return self.a
    def symbol_select(self,*args):return True
    def symbol_info(self,s):return S(name=s,point=.01,trade_tick_size=.01,digits=2,trade_stops_level=1,trade_freeze_level=0,volume_min=.01,volume_step=.01,volume_max=1.,filling_mode=3)
    def symbol_info_tick(self,s):return S(bid=109.99,ask=110.,time=time.time())
    def orders_get(self):return tuple(self.orders)
    def positions_get(self):return tuple(self.positions)
    def history_deals_get(self,*args,**kwargs):return ()
    def history_orders_get(self,*args,**kwargs):return ()
    def order_calc_profit(self,typ,s,volume,entry,exit):return (1 if typ==0 else -1)*(exit-entry)*volume*100
    def order_calc_margin(self,*args):return 1.
    def order_check(self,req):return S(retcode=0)
    def order_send(self,req):
        self.sent.append(req.copy())
        if self.next_result=="unknown":return None
        if self.next_result=="reject":return S(retcode=self.TRADE_RETCODE_NO_MONEY,order=0,deal=0)
        ticket=100+len(self.sent)
        self.orders.append(S(symbol=req["symbol"],ticket=ticket,magic=req["magic"],comment=req["comment"],type=req["type"],price_open=req["price"],sl=req["sl"],volume_current=req["volume"]))
        return S(retcode=self.TRADE_RETCODE_PLACED,order=ticket,deal=0)
class GatewayIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.store=Store(self.tmp.name);self.b=Broker();self.core=Core(global_risk=200,daily_limit=200)
        profile,rev=self.core.profile("BTCUSDm")
        self.core.apply("BTCUSDm",replace(profile,risk_usd=100,lot_mode="fixed",fixed_lot=.01,max_positions=3,max_pending=3,extra_frames=("M15","H1","H4")),rev)
        self.gateway=DemoGateway(self.core,self.store,self.b);self.expected=(123,"FAKE","DEMO")
        self.assertEqual(self.gateway.arm(self.expected)["status"],"ACCOUNT_ARMED")
    def send(self,frame,entry=100,side=1,kind="LIMIT"):
        _,rev=self.core.profile("BTCUSDm")
        p=Proposal("BTCUSDm",rev,side,entry,entry-side*10,entry+side*30,time.time()+300,kind=kind,frame=frame)
        r=Review(p.id,p.symbol,rev,"approve",time.time()+180,("bar",))
        return self.gateway.execute(p,r,{"bar":True},0,1,expected=self.expected)
    def test_compatible_layers_and_opposition(self):
        a=self.send("M30",100);self.assertEqual(a["code"],"BROKER_ACCEPTED")
        self.assertEqual(self.send("H1",105)["code"],"BROKER_ACCEPTED")
        self.assertEqual(self.send("H4",120,-1)["code"],"OPPOSING_EXPOSURE")
        self.assertEqual(self.send("M30",95)["code"],"FRAME_ALREADY_EXPOSED")
        self.assertEqual(self.send("H4",90)["code"],"BROKER_ACCEPTED")
        self.assertEqual(self.send("M15",85)["code"],"PENDING_CAP")
        self.assertEqual(len(self.b.sent),3)
    def test_netting(self):
        self.b.a.margin_mode=0
        self.assertEqual(self.send("M30")["code"],"BROKER_ACCEPTED")
        self.assertEqual(self.send("H1",95)["code"],"NETTING_LAYER_BLOCK")
    def test_definitive_rejection_and_unknown(self):
        self.b.next_result="reject"
        self.assertEqual(self.send("M30")["code"],"BROKER_REJECTED");self.assertFalse(self.gateway.uncertain)
        self.b.next_result="unknown"
        self.assertEqual(self.send("M30")["code"],"UNKNOWN_NO_RETRY");self.assertTrue(self.gateway.uncertain)
        self.assertEqual(self.send("H1",95)["code"],"AUTHORIZATION_CHANGED")
        self.assertEqual(len(self.b.sent),2)
    def test_recovery_protection_only(self):
        self.b.next_result="unknown";self.assertEqual(self.send("M30")["code"],"UNKNOWN_NO_RETRY")
        g=DemoGateway(self.core,self.store,self.b)
        self.assertEqual(g.arm(self.expected)["status"],"PROTECTION_ONLY")
        self.assertTrue(g.uncertain);self.assertIs(g._check(self.b,protect=True),self.b.a)
        with self.assertRaises(RuntimeError):g._check(self.b)
    def test_paused_no_send(self):
        self.core.pause(True);self.assertEqual(self.send("M30")["code"],"ENTRIES_PAUSED");self.assertFalse(self.b.sent)
    def test_pause_resume_invalidates_old_manual_review(self):
        permit=self.core.entry_token();self.core.pause(True);self.core.pause(False)
        self.assertTrue(permit.is_set());self.assertFalse(self.core.entry_token().is_set())
        _,rev=self.core.profile("BTCUSDm");p=Proposal("BTCUSDm",rev,1,100,90,130,time.time()+300,kind="LIMIT",frame="M30")
        review=Review(p.id,p.symbol,rev,"approve",time.time()+180,("bar",))
        self.assertEqual(self.gateway.execute(p,review,{"bar":True},0,1,expected=self.expected,permit=permit)["code"],"ENTRIES_PAUSED")
        self.assertFalse(self.b.sent)
    def test_real_and_currency_identity(self):
        self.b.a.trade_mode=2
        with self.assertRaises(RuntimeError):self.send("M30")
        self.assertFalse(self.gateway.armed)
        self.b.a.trade_mode=0;self.b.a.currency="EUR"
        with self.assertRaises(RuntimeError):self.gateway.arm(self.expected)
        self.assertEqual(len(self.b.sent),0)

    def test_reauthorization_invalidates_queued_review(self):
        old=self.gateway.authorization
        self.gateway.arm(self.expected)
        _,rev=self.core.profile('BTCUSDm')
        p=Proposal('BTCUSDm',rev,1,100,90,130,time.time()+300,kind='LIMIT',frame='M30')
        r=Review(p.id,p.symbol,rev,'approve',time.time()+180,('bar',))
        self.assertEqual(self.gateway.execute(p,r,{'bar':True},0,1,expected=self.expected,authorization=old)['code'],'AUTHORIZATION_CHANGED')
        self.assertEqual(self.b.sent,[])

    def test_external_order_arrives_during_check(self):
        def check(req):
            self.b.orders.append(S(symbol="XAUUSDm",ticket=501,magic=0,comment="",type=2,price_open=100,sl=90,volume_current=.01))
            return S(retcode=0)
        self.b.order_check=check
        self.assertEqual(self.send("M30")["code"],"FINAL_EXPOSURE_CHANGED")
        self.assertEqual(self.b.sent,[])
    def test_pending_crosses_during_check(self):
        def check(req):
            self.b.symbol_info_tick=lambda s:S(bid=99.98,ask=99.99,time=time.time())
            return S(retcode=0)
        self.b.order_check=check
        self.assertEqual(self.send("M30")["code"],"LIMIT_WRONG_SIDE")
        self.assertEqual(self.b.sent,[])
    def test_margin_changes_during_check(self):
        def check(req):
            self.b.a.margin_free=.5
            return S(retcode=0)
        self.b.order_check=check
        self.assertEqual(self.send("M30")["code"],"MARGIN_LOW")
        self.assertEqual(self.b.sent,[])
