"""Continuous account-authorized controller. No model approval fabricated."""
import time, threading
from uuid import uuid4
from .core import SYMBOLS
from dataclasses import replace
from .multi_frame import data_for
from .decision import ranked
from .analytics import extra
from .review import request_review,ReviewRejected
from .trade_learning import experience_for
from .adaptive import adaptive_score,context_for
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
    def step(self,snapshot,model,commission,slip,research=None,only_symbol=None,experience=None,experience_filter=False,trace=None):
        cycle=uuid4().hex[:10]
        def emit(stage,**data):
            if trace is not None:
                try:trace({"cycle":cycle,"stage":stage,"time":time.time(),**data})
                except Exception:pass  # Observability must never change execution.
        with self.lock:permit=self.permit;epoch=self.epoch
        authorization=getattr(self.gateway,"authorization",None)
        def active():
            return self.enabled and self.epoch==epoch and permit is self.permit and not permit.is_set() and not self.core.paused()
        if not active():return []
        if not self.gateway.armed or self.gateway.uncertain:
            self.stop();return [{"code":"DISARMED_OR_UNCERTAIN"}]
        if not snapshot or not 0<=time.time()-snapshot.get("time",0)<=30:return [{"code":"STALE_SNAPSHOT"}]
        expected=tuple(snapshot.get("account_id",[]))
        if expected!=(*self.gateway.armed,self.gateway.armed_mode):
            self.stop();return [{"code":"ACCOUNT_CHANGED"}]
        out=[]
        for symbol in ((only_symbol,) if only_symbol in SYMBOLS else SYMBOLS):
            if not active() or self.gateway.uncertain:return out
            p,rev=self.core.profile(symbol)
            emit("CYCLE_START",symbol=symbol,frames=[p.frame,*p.extra_frames])
            occupied=sum(x["symbol"]==symbol for x in snapshot.get("orders",[])+snapshot.get("positions",[]))
            if not p.enabled or occupied>=p.max_positions:
                emit("SKIP",symbol=symbol,code="SYMBOL_DISABLED" if not p.enabled else "POTENTIAL_POSITION_CAP");continue
            now=time.time()
            if now-snapshot["time"]>30:break
            external=(research or {}).get(symbol,{})
            emit("RESEARCH_USED",symbol=symbol,sources=list(external))
            guard=event_guard(symbol,external,now)
            if guard:
                emit("SKIP",symbol=symbol,code=guard.get("code","EVENT_GUARD"));out.append({"symbol":symbol,**guard});continue
            candidates=[]
            for frame in (p.frame,*p.extra_frames):
                emit("FRAME_START",symbol=symbol,frame=frame)
                data=data_for(snapshot.get("symbols",{}).get(symbol,{}),frame)
                if data.get("frame")!=frame or not data.get("bars"):
                    emit("FRAME_RESULT",symbol=symbol,frame=frame,code="NO_BARS");out.append({"symbol":symbol,"frame":frame,"code":"NO_BARS"});continue
                if not now-10<=data.get("tick_time",0)<=now+2:
                    emit("FRAME_RESULT",symbol=symbol,frame=frame,code="QUOTE_STALE_OR_SESSION_CLOSED");out.append({"symbol":symbol,"frame":frame,"code":"QUOTE_STALE_OR_SESSION_CLOSED"});continue
                try:
                    profile=replace(p,frame=frame)
                    ind=extra(data["bars"],frame,now)
                    key=(rev,ind["closed_at"])
                    with self.lock:
                        if not active():return out
                        record=self.seen.get((symbol,frame))
                        if record is None or record["key"]!=key:
                            record={"key":key,"attempts":{},"accepted":False}
                            self.seen[(symbol,frame)]=record
                        if record["accepted"]:
                            emit("FRAME_RESULT",symbol=symbol,frame=frame,code="ALREADY_ACCEPTED_THIS_CANDLE");continue
                    choices,diagnostic=ranked(symbol,profile,rev,data,now)
                    emit("FRAME_RESULT",symbol=symbol,frame=frame,code=diagnostic.get("code","RANKED"),count=len(choices))
                    if not choices:out.append({"symbol":symbol,"frame":frame,**diagnostic});continue
                    for choice in choices:
                        proposal=replace(choice.proposal,frame=frame)
                        ident=(proposal.kind,proposal.side,round(proposal.entry,8),round(proposal.stop,8),round(proposal.target,8))
                        with self.lock:
                            previous=record["attempts"].get(ident)
                            if previous and (previous[2] or now<previous[1]):continue
                        history=experience_for(experience,symbol,frame,proposal.kind,p.strategy)
                        if experience_filter and history.get("consistent_negative"):
                            out.append({"symbol":symbol,"frame":frame,"code":"NEGATIVE_EXPERIENCE_FILTER","kind":proposal.kind});continue
                        score=adaptive_score(choice,experience,symbol,frame,p.adaptive_rank)
                        evidence={"mt5_closed_bars":ind,"experience":history,"calibration":context_for(experience,symbol,frame,proposal,choice.evidence),"quality":choice.evidence,"external_research":external,"mt5_quote":{"bid":data["bid"],"ask":data["ask"],"time":data["tick_time"]}}
                        candidates.append((score,choice.evidence["rr_after_spread"],proposal,evidence,ident,record))
                except Exception as exc:
                    emit("FRAME_RESULT",symbol=symbol,frame=frame,code="AUTO_ERROR");out.append({"symbol":symbol,"frame":frame,"code":"AUTO_ERROR","detail":str(exc)[:180]})
            # Compare every enabled horizon before consuming any neural review or sending an order.
            candidates.sort(key=lambda x:(x[0],x[1]),reverse=True)
            emit("RANKED",symbol=symbol,count=len(candidates),candidates=[{"frame":v[2].frame,"kind":v[2].kind,"side":v[2].side,"entry":v[2].entry,"stop":v[2].stop,"target":v[2].target,"score":round(v[0],2)} for v in candidates[:6]])
            if candidates:
                out.append({"symbol":symbol,"code":"MULTI_FRAME_RANKED","candidates":[{"frame":v[2].frame,"kind":v[2].kind,"side":v[2].side,"entry":v[2].entry,"stop":v[2].stop,"target":v[2].target,"score":round(v[0],2)} for v in candidates],"note":"Heuristic scores, not probabilities"})
            reviewed=0
            for score,rr,proposal,evidence,ident,record in candidates:
                if not active() or self.gateway.uncertain:return out
                if reviewed>=3 or time.time()-snapshot["time"]>30:break
                if self.core.profile(symbol)[1]!=rev:break
                with self.lock:
                    if not active():return out
                    previous=record["attempts"].get(ident)
                    if previous and (previous[2] or time.time()<previous[1]):continue
                    # Bound review attempts per horizon/candle, including newly generated geometries.
                    if sum(v[0] for v in record["attempts"].values())>=6:continue
                    attempt=(previous[0] if previous else 0)+1
                    record["attempts"][ident]=(attempt,time.time(),True)
                reviewed+=1
                emit("AI_REVIEW",symbol=symbol,frame=proposal.frame,kind=proposal.kind,side=proposal.side,entry=proposal.entry,stop=proposal.stop,target=proposal.target)
                try:review=self.reviewer(proposal,model,evidence)
                except ReviewRejected as exc:
                    emit("AI_RESULT",symbol=symbol,frame=proposal.frame,code="AI_DECLINED")
                    out.append({"symbol":symbol,"frame":proposal.frame,"code":"AI_DECLINED","kind":proposal.kind,"detail":str(exc)});continue
                except Exception as exc:
                    with self.lock:
                        if self.epoch==epoch and attempt<2:record["attempts"][ident]=(attempt,time.time()+30,False)
                    emit("AI_RESULT",symbol=symbol,frame=proposal.frame,code="AI_UNCONFIRMED")
                    out.append({"symbol":symbol,"frame":proposal.frame,"code":"AI_UNCONFIRMED","attempt":attempt,"retry_allowed":attempt<2,"detail":str(exc)[:180]});break
                emit("AI_RESULT",symbol=symbol,frame=proposal.frame,code="AI_REVIEW_RETURNED")
                if not active():return out
                if self.core.profile(symbol)[1]!=rev:break
                kwargs={"expected":expected,"permit":permit}
                if authorization is not None:kwargs["authorization"]=authorization
                try:
                    emit("GATEWAY_CHECK",symbol=symbol,frame=proposal.frame)
                    result=self.gateway.execute(proposal,review,evidence,commission,slip,**kwargs)
                    emit("GATEWAY_RESULT",symbol=symbol,frame=proposal.frame,code=result.get("code","UNKNOWN"))
                    row={"symbol":symbol,"frame":proposal.frame,**result}
                    out.append(row);self.store.event("auto_demo",row)
                    if result["code"]=="BROKER_ACCEPTED":
                        with self.lock:record["accepted"]=True
                        break
                    if self.gateway.uncertain:return out
                except Exception as exc:
                    emit("GATEWAY_RESULT",symbol=symbol,frame=proposal.frame,code="AUTO_ERROR")
                    out.append({"symbol":symbol,"frame":proposal.frame,"code":"AUTO_ERROR","detail":str(exc)[:180]});break
            emit("CYCLE_END",symbol=symbol)
        return out

