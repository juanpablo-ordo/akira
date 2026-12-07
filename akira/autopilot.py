"""Continuous account-authorized controller. No model approval fabricated."""
import time, threading
from .core import SYMBOLS
from dataclasses import replace
from .multi_frame import data_for
from .decision import ranked
from .analytics import extra
from .review import request_review,ReviewRejected
from .trade_learning import experience_for
from .adaptive import adaptive_order,context_for
from .research_hub import event_guard

class Autopilot:
    def __init__(self,core,gateway,store,reviewer=request_review):
        self.core=core; self.gateway=gateway;self.store=store;self.reviewer=reviewer
        self.lock=threading.RLock();self.enabled=False;self.epoch=0;self.seen={};self.permit=threading.Event();self.permit.set()
    def enable(self):
        with self.lock:
            if not self.gateway.armed or self.gateway.uncertain:raise RuntimeError("Autoriza primero la cuenta conectada")
            self.permit.set();self.permit=threading.Event();self.epoch+=1;self.enabled=True;self.seen.clear()
    def stop(self):
        with self.lock:self.permit.set();self.enabled=False;self.epoch+=1
    def step(self,snapshot,model,commission,slip,research=None,only_symbol=None,experience=None,experience_filter=False):
        with self.lock:permit=self.permit
        authorization=getattr(self.gateway,"authorization",None)
        if permit.is_set():return []
        if only_symbol in SYMBOLS:
            p,_=self.core.profile(only_symbol);out=[]
            for f in (p.frame,*p.extra_frames):
                if permit.is_set():break
                rows=self._step(snapshot,model,commission,slip,research,only_symbol,experience,experience_filter,f,permit,authorization);out.extend(rows)
                if any(r.get('code')=='BROKER_ACCEPTED' for r in rows) or self.gateway.uncertain:break
            return out
        return self._step(snapshot,model,commission,slip,research,only_symbol,experience,experience_filter,None,permit,authorization)
    def _step(self,snapshot,model,commission,slip,research,only_symbol,experience,experience_filter,frame,permit,authorization):
        with self.lock:
            if not self.enabled or permit is not self.permit or permit.is_set():return []
            epoch=self.epoch
        if self.core.snapshot()["paused"]:return [{"code":"PAUSED"}]
        if not self.gateway.armed or self.gateway.uncertain:
            self.stop();return [{"code":"DISARMED_OR_UNCERTAIN"}]
        if not snapshot or time.time()-snapshot.get("time",0)>30:
            return [{"code":"STALE_SNAPSHOT"}]
        expected=tuple(snapshot.get("account_id",[]))
        if not self.gateway.armed or expected!=(*self.gateway.armed,self.gateway.armed_mode):
            self.stop();return [{"code":"ACCOUNT_CHANGED"}]
        # Reconciliation and protection are a separate worker, even without a model.
        occupied={s:sum(x["symbol"]==s for x in snapshot.get("orders",[])+snapshot.get("positions",[])) for s in SYMBOLS}
        out=[]
        for symbol in ((only_symbol,) if only_symbol in SYMBOLS else SYMBOLS):
            p,rev=self.core.profile(symbol);data=snapshot.get("symbols",{}).get(symbol,{})
            if frame:
                if frame not in (p.frame,*p.extra_frames):continue
                p=replace(p,frame=frame);data=data_for(data,frame)
            seen_key=(symbol,p.frame)
            if not p.enabled or occupied[symbol]>=p.max_positions or data.get("frame")!=p.frame or not data.get("bars"):continue
            try:
                now=time.time();bars=data["bars"];ind=extra(bars,p.frame,now)
                if now-data.get("tick_time",0)>10:
                    out.append({"symbol":symbol,"frame":p.frame,"code":"QUOTE_STALE_OR_SESSION_CLOSED"});continue
                key=(symbol,rev,ind["closed_at"])
                external=(research or {}).get(symbol,{})
                guard=event_guard(symbol,external,now)
                if guard:out.append({"symbol":symbol,**guard});continue
                with self.lock:
                    if not self.enabled or self.epoch!=epoch:return out
                    previous=self.seen.get(seen_key)
                    if previous and previous[0]==key:
                        if previous[3] or now<previous[2]:continue
                        attempt=previous[1]+1
                    else:attempt=1
                    self.seen[seen_key]=(key,attempt,now,True)
                choices,diagnostic=ranked(symbol,p,rev,data,now)
                if not choices:
                    out.append({"symbol":symbol,**diagnostic});continue
                # Prefer continuation with executable geometry; never inflate TP or lower risk checks.
                choices=adaptive_order(choices,experience,symbol,p.frame,p.adaptive_rank)
                for choice in choices[:3]:
                    proposal=replace(choice.proposal,frame=p.frame)
                    history=experience_for(experience,symbol,p.frame,proposal.kind,p.strategy)
                    if experience_filter and history.get("consistent_negative"):
                        out.append({"symbol":symbol,"code":"NEGATIVE_EXPERIENCE_FILTER","kind":proposal.kind,"history":history});continue
                    evidence={"mt5_closed_bars":ind,"experience":history,"calibration":context_for(experience,symbol,p.frame,proposal,choice.evidence),"quality":choice.evidence,"external_research":external,"mt5_quote":{"bid":data["bid"],"ask":data["ask"],"time":data["tick_time"]}}
                    try:review=self.reviewer(proposal,model,evidence)
                    except ReviewRejected as exc:
                        out.append({"symbol":symbol,"code":"AI_DECLINED","kind":proposal.kind,"detail":str(exc)});continue
                    except Exception as exc:
                        with self.lock:
                            if self.epoch==epoch and attempt<2:self.seen[seen_key]=(key,attempt,time.time()+30,False)
                        out.append({"symbol":symbol,"code":"AI_UNCONFIRMED","attempt":attempt,"retry_allowed":attempt<2,"detail":str(exc)[:180]});break
                    # Never hold the controller lock across broker I/O. The captured cancellation event is checked at the gateway.
                    with self.lock:
                        if not self.enabled or self.epoch!=epoch or self.core.paused() or permit.is_set():return out
                    kwargs={"expected":expected,"permit":permit}
                    if authorization is not None:kwargs["authorization"]=authorization
                    result=self.gateway.execute(proposal,review,evidence,commission,slip,**kwargs)
                    out.append({"symbol":symbol,**result});self.store.event("auto_demo",out[-1])
                    if result["code"]=="BROKER_ACCEPTED" or self.gateway.uncertain:return out
            except Exception as e:
                out.append({"symbol":symbol,"code":"AUTO_ERROR","detail":str(e)[:180]})
        return out
