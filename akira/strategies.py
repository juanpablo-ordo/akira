"""Independent hypotheses for continuation, structural breakout and pullback limit."""
from statistics import mean
from dataclasses import replace
from .market import indicators,candidate
from .core import Proposal,FRAMES

def proposals(symbol,profile,revision,bars,now):
    if not profile.enabled:return []
    if profile.strategy=="PENDINGS":profile=replace(profile,pending_only=True)
    d=indicators(bars,profile.frame,now)
    atr=d["atr14"]; price=bars[-1].c
    if atr<=0:return []
    side=1 if d["ema21"]>d["ema50"] else -1 if d["ema21"]<d["ema50"] else 0
    out=[]
    p=candidate(symbol,profile,revision,bars,now)
    if p:out.append(p)
    if not side:return out
    # Frame-specific lookbacks; hypotheses need independent calibration.
    n={"M15":12,"M30":16,"H1":20,"H4":24}[profile.frame]
    recent=bars[-n:]
    far=max(b.h for b in recent) if side==1 else min(b.l for b in recent)
    near=min(b.l for b in bars[-6:]) if side==1 else max(b.h for b in bars[-6:])
    candidates=[("LIMIT",d["ema21"],near,far),("STOP",far+side*atr*.12,near,far+side*atr*2.5)]
    for kind,entry,stop,target in candidates:
        if kind=="LIMIT" and side*(price-entry)<atr*.15:continue
        if kind=="STOP" and side*(entry-price)<atr*.1:continue
        risk=side*(entry-stop);reward=side*(target-entry)
        if min(entry,stop,target)<=0 or risk<atr*.3 or risk>atr*4 or reward/risk<profile.min_rr:continue
        out.append(Proposal(symbol,revision,side,entry,stop,target,now+FRAMES[profile.frame]*2,kind))
    return [p for p in out if p.kind=="RUNNER"] if profile.strategy=="RUNNER" else out
