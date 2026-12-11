"""Explainable multi-timeframe decision engine. Scores are heuristics, NOT win probabilities."""
from dataclasses import dataclass
from statistics import mean,median
from math import isfinite
from .core import FRAMES,Proposal
from .analytics import extra
from .strategies import proposals,permitted,CATALOG
from .adaptive import regime

@dataclass(frozen=True)
class Decision:
    proposal: Proposal
    score: float
    reasons: tuple
    evidence: dict

def sign(x):
    return 1 if x>0 else -1 if x<0 else 0

def context(bars,frame,now):
    d=extra(bars,frame,now);atr=d["atr14"]
    if atr<=0:raise ValueError("ATR_ZERO")
    last=bars[-1]
    d["direction"]=sign(d["ema21"]-d["ema50"])
    d["trend_strength_atr"]=abs(d["ema21"]-d["ema50"])/atr
    d["impulse_atr"]=(last.c-last.o)/atr
    d["sweep_high"]=last.h>max(b.h for b in bars[-13:-1]) and last.c<max(b.h for b in bars[-13:-1])
    d["sweep_low"]=last.l<min(b.l for b in bars[-13:-1]) and last.c>min(b.l for b in bars[-13:-1])
    ranges=[b.h-b.l for b in bars[-41:-1]]
    d["range_shock"]= (last.h-last.l)/max(median(ranges),atr*.1)
    d.update(regime(bars,atr))
    d["regime"]="trend" if d["adx14_simple"]>=23 and d["trend_strength_atr"]>=.5 and d["efficiency"]>=.18 else "range" if d["adx14_simple"]<19 and d["efficiency"]<.25 else "transition"
    return d

def ranked(symbol,profile,revision,data,now):
    """Use only timestamped, closed MT5 bars and executable quote. No synthetic higher frames."""
    bars=data.get("bars",[])
    if not profile.enabled:return [],{"code":"DISABLED"}
    if not bars or data.get("frame")!=profile.frame:return [],{"code":"NO_BARS"}
    tick=data.get("tick_time",0);bid=data.get("bid",0);ask=data.get("ask",0)
    if not all(isinstance(x,(int,float)) and isfinite(x) for x in (tick,bid,ask)) or not 0<bid<=ask or not now-10<=tick<=now+2:
        return [],{"code":"STALE_OR_INVALID_QUOTE"}
    local=context(bars,profile.frame,now);atr=local["atr14"];spread=ask-bid
    if spread>atr*.15:return [],{"code":"SPREAD_EXCESSIVE","spread_atr":spread/atr}
    if local["range_shock"]>4 or local["volatility"]=="shock":return [],{"code":"VOLATILITY_SHOCK","ratio":local["range_shock"]}
    htf={}
    for f,history in data.get("higher",{}).items():
        if f not in FRAMES or FRAMES[f]<=FRAMES[profile.frame]:continue
        try:htf[f]=context(history,f,now)
        except (ValueError,TypeError,KeyError):continue
    required={"M15":"H1","M30":"H1","H1":"H4"}.get(profile.frame)
    if required and required not in htf:return [],{"code":"HIGHER_FRAME_UNAVAILABLE","required":required}
    choices=proposals(symbol,profile,revision,bars,now)
    # Sweep/reclaim hypothesis: never enter against strong higher-frame direction.
    for side,sweep in ((1,local["sweep_low"]),(-1,local["sweep_high"])):
        if not sweep or local["direction"]!=side or (required and htf[required]["direction"]!=side):continue
        entry=bars[-1].c
        stop=bars[-1].l-atr*.15 if side==1 else bars[-1].h+atr*.15
        target=max(b.h for b in bars[-25:-1]) if side==1 else min(b.l for b in bars[-25:-1])
        if profile.pending_only or profile.strategy=="PENDINGS":
            entry=entry-side*atr*.20
        if min(entry,stop,target)>0 and side*(entry-stop)>atr*.3 and side*(target-entry)>0:
            p=Proposal(symbol,revision,side,entry,stop,target,now+FRAMES[profile.frame],"LIMIT" if profile.pending_only or profile.strategy=="PENDINGS" else "RUNNER")
            if p.rr>=profile.min_rr:choices.append(p)
    # Symmetric impulse continuation, target must be an observed higher-frame level.
    side=local["direction"]
    if side and local["regime"]=="trend" and side*local["impulse_atr"]>=.8 and (local["volume_ratio"] or 0)>=1.25 and (not required or htf[required]["direction"]==side):
        pivot=max(b.h for b in bars[-16:-1]) if side==1 else min(b.l for b in bars[-16:-1])
        if side*(bars[-1].c-pivot)>atr*.15:
            entry=bars[-1].c;stop=(min(b.l for b in bars[-5:]) if side==1 else max(b.h for b in bars[-5:]))-side*atr*.15
            levels=[b.h if side==1 else b.l for f,seq in data.get("higher",{}).items() if f in FRAMES and FRAMES[f]>FRAMES[profile.frame] for b in seq[-60:] if b.opened+FRAMES[f]<=now]
            levels=[v for v in levels if side*(v-entry)>0]
            if levels and min(entry,stop)>0 and side*(entry-stop)>atr*.3:
                target=min(levels) if side==1 else max(levels)
                kind="LIMIT" if profile.pending_only or profile.strategy=="PENDINGS" else "RUNNER"
                if kind=="LIMIT":entry=pivot
                if side*(entry-stop)>atr*.3 and side*(target-entry)>0:
                    proposal=Proposal(symbol,revision,side,entry,stop,target,now+FRAMES[profile.frame],kind)
                    if proposal.rr>=profile.min_rr:choices.append(proposal)
    scored=[]; rejected=[]
    for p in choices:
        if not permitted(profile,p.kind):continue
        stopdist=abs(p.entry-p.stop)
        reward=abs(p.target-p.entry)
        rr_after=(reward-spread)/(stopdist+spread)
        reason=[]
        if rr_after<profile.min_rr:reason.append("NET_RR_LOW")
        if stopdist<atr*.3 or stopdist>atr*4:reason.append("STOP_DISTANCE")
        if p.kind=="RUNNER" and abs((ask if p.side==1 else bid)-p.entry)>stopdist*.1:reason.append("ENTRY_MOVED")
        if p.kind=="LIMIT" and p.side*((ask if p.side==1 else bid)-p.entry)<=spread:reason.append("LIMIT_INVALID")
        if p.kind=="STOP" and p.side*(p.entry-(ask if p.side==1 else bid))<=spread:reason.append("STOP_INVALID")
        if required and htf[required]["direction"]!=p.side:reason.append("HIGHER_TREND_CONFLICT")
        if local["regime"]=="range" and p.kind!="LIMIT":reason.append("RANGE_BREAKOUT_UNCONFIRMED")
        if p.side*local["impulse_atr"]<-.7:reason.append("OPPOSING_IMPULSE")
        if reason:
            rejected.append({"kind":p.kind,"side":p.side,"reasons":reason});continue
        score=40+min(18,rr_after*6)+min(12,local["trend_strength_atr"]*8)
        why=["R:R tras spread", "SL estructural dentro del rango ATR"]
        if required:score+=14;why.append("Dirección superior alineada")
        if local["regime"]=="trend":score+=8;why.append("Régimen tendencial")
        if local["volume_ratio"] is not None and local["volume_ratio"]>=1.2:score+=5;why.append("Volumen de ticks elevado")
        if (p.side==1 and local["sweep_low"]) or (p.side==-1 and local["sweep_high"]):score+=3;why.append("Barrido y recuperación")
        score=min(100,score)
        evidence={"local":local,"higher":htf,"spread":spread,"rr_after_spread":rr_after,
                  "heuristic_score":round(score,1),"reasons":why,"not_probability":True,"strategy_horizon":CATALOG[profile.frame]}
        scored.append(Decision(p,score,tuple(why),evidence))
    scored.sort(key=lambda x:(x.score,x.evidence["rr_after_spread"]),reverse=True)
    return scored,{"code":"RANKED" if scored else "NO_QUALIFIED_SIGNAL","rejected":rejected,"regime":local["regime"],"higher_frames":list(htf)}

