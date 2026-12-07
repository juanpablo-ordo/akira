import unittest,time
from dataclasses import replace
from types import SimpleNamespace as S
from unittest.mock import patch
from akira.core import Core,Proposal,Review
from akira.decision import Decision
from akira.autopilot import Autopilot
from akira.review import ReviewRejected

class Priority(unittest.TestCase):
    def setUp(self):
        self.core=Core()
        p,r=self.core.profile("BTCUSDm")
        self.core.apply("BTCUSDm",replace(p,extra_frames=("H1","H4")),r)
        self.sent=[];self.reviews=[];self.rank_calls=[]
        self.gateway=S(armed=(123,"FAKE"),armed_mode="DEMO",uncertain=False,execute=self.execute)
        self.auto=Autopilot(self.core,self.gateway,S(event=lambda *args:None),self.review)
        self.auto.enable()
        self.now=time.time()
        self.snapshot={"time":self.now,"account_id":[123,"FAKE","DEMO"],"positions":[],"orders":[],"symbols":{"BTCUSDm":{"frame":"M30","bars":[1],"histories":{"M30":[1],"H1":[2],"H4":[3]},"tick_time":self.now,"bid":109.99,"ask":110.}}}
    def execute(self,p,*args,**kwargs):
        self.sent.append(p.frame);return {"code":"BROKER_ACCEPTED"}
    def review(self,p,model,evidence):
        self.reviews.append(p.frame)
        self.assertEqual(set(self.rank_calls),{"M30","H1","H4"})
        return Review(p.id,p.symbol,p.revision,"approve",time.time()+100,("quality",))
    def ranked(self,symbol,p,rev,data,now):
        self.rank_calls.append(p.frame)
        score={"M30":60,"H1":90,"H4":75}[p.frame]
        proposal=Proposal(symbol,rev,1,100,90,130,now+600,kind="LIMIT")
        return [Decision(proposal,score,(),{"rr_after_spread":2.9})],{"code":"RANKED"}
    def step(self,trace=None):
        with patch("akira.autopilot.extra",return_value={"closed_at":100}),patch("akira.autopilot.ranked",side_effect=self.ranked),patch("akira.autopilot.event_guard",return_value=None):
            return self.auto.step(self.snapshot,"mock",0,1,only_symbol="BTCUSDm",trace=trace)
    def test_all_frames_ranked_first(self):
        rows=self.step()
        self.assertEqual(self.sent,["H1"])
        self.assertEqual(rows[0]["candidates"][0]["frame"],"H1")
    def test_rejected_highest_falls_back(self):
        def review(p,*args):
            if p.frame=="H1":raise ReviewRejected("reject")
            return self.review(p,*args)
        self.auto.reviewer=review
        self.step()
        self.assertEqual(self.sent,["H4"])
    def test_accepted_frame_not_repeated_same_candle(self):
        self.step();self.step()
        self.assertEqual(self.sent,["H1","H4"])
    def test_stop_during_review_prevents_send(self):
        def review(p,*args):
            self.auto.stop();return self.review(p,*args)
        self.auto.reviewer=review;self.step()
        self.assertEqual(self.sent,[])

    def test_trace_ranked_before_review_and_send(self):
        events=[]
        def review(p,*args):
            self.assertEqual(events[-1]["stage"],"AI_REVIEW")
            self.assertTrue(any(e["stage"]=="RANKED" for e in events))
            return self.review(p,*args)
        self.auto.reviewer=review
        self.step(events.append)
        self.assertEqual(self.sent,["H1"])
        self.assertEqual([e["stage"] for e in events if e["stage"] in ("AI_REVIEW","GATEWAY_CHECK","GATEWAY_RESULT")],["AI_REVIEW","GATEWAY_CHECK","GATEWAY_RESULT"])
    def test_trace_failure_not_a_trade_failure(self):
        def broken(_):raise RuntimeError("UI disconnected")
        self.step(broken)
        self.assertEqual(self.sent,["H1"])
