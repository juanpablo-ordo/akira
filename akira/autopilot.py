"""Continuous demo-only controller. No model approval fabricated, no live account path."""
import time, threading
from .core import SYMBOLS
from .decision import ranked
from .analytics import extra
from .review import request_review
from .research_hub import event_guard

class Autopilot:
    def __init__(self,core,gateway,store,reviewer=request_review):
        self.core=core; self.gateway=gateway;self.store=store;self.reviewer=reviewer
        self.lock=threading.RLock();self.enabled=False;self.epoch=0;self.seen={}
    def enable(self):
        with self.lock:
            if not self.gateway.armed or self.gateway.uncertain:raise RuntimeError("Autoriza primero la cuenta demo")
            self.epoch+=1;self.enabled=True;self.seen.clear()
    def stop(self):
        with self.lock:self.enabled=False;self.epoch+=1
    def step(self,snapshot,model,commission,slip,research=None):
        with self.lock:
            if not self.enabled:return []
            epoch=self.epoch
        if self.core.snapshot()["paused"]:return [{"code":"PAUSED"}]
        if not self.gateway.armed or self.gateway.uncertain:
            self.stop();return [{"code":"DISARMED_OR_UNCERTAIN"}]
        if not snapshot or time.time()-snapshot.get("time",0)>30:
            return [{"code":"STALE_SNAPSHOT"}]
        # Reconciliation and protection are a separate worker, even without a model.
        occupied={x["symbol"] for x in snapshot.get("orders",[])+snapshot.get("positions",[])}
        out=[]
        for symbol in SYMBOLS:
            p,rev=self.core.profile(symbol);data=snapshot.get("symbols",{}).get(symbol,{})
            if not p.enabled or symbol in occupied or data.get("frame")!=p.frame or not data.get("bars"):continue
            try:
                now=time.time();bars=data["bars"];ind=extra(bars,p.frame,now)
                if now-data.get("tick_time",0)>10:continue
                key=(symbol,rev,ind["closed_at"])
                with self.lock:
                    if not self.enabled or self.epoch!=epoch:return out
                    if self.seen.get(symbol)==key:continue
                    self.seen[symbol]=key
                external=(research or {}).get(symbol,{})
                guard=event_guard(symbol,external,now)
                if guard:out.append({"symbol":symbol,**guard});continue
                choices,diagnostic=ranked(symbol,p,rev,data,now)
                if not choices:
                    out.append({"symbol":symbol,**diagnostic});continue
                # Prefer continuation with executable geometry; never inflate TP or lower risk checks.
                for choice in choices[:3]:
                    proposal=choice.proposal
                    evidence={"mt5_closed_bars":ind,"quality":choice.evidence,"external_research":external,"mt5_quote":{"bid":data["bid"],"ask":data["ask"],"time":data["tick_time"]}}
                    try:review=self.reviewer(proposal,model,evidence)
                    except Exception as exc:
                        out.append({"symbol":symbol,"code":"AI_UNCONFIRMED","detail":str(exc)[:180]});break
                    # Serialize final permission against stop and configuration revisions.
                    with self.lock:
                        if not self.enabled or self.epoch!=epoch or self.core.snapshot()["paused"]:return out
                        result=self.gateway.execute(proposal,review,evidence,commission,slip)
                    out.append({"symbol":symbol,**result});self.store.event("auto_demo",out[-1])
                    if result["code"]=="DEMO_BROKER_ACCEPTED" or self.gateway.uncertain:return out
            except Exception as e:
                out.append({"symbol":symbol,"code":"AUTO_ERROR","detail":str(e)[:180]})
        return out
