"""Distinct causal hypotheses by horizon; not calibrated probabilities."""
from statistics import mean
from .market import indicators
from .core import Proposal,FRAMES
CATALOG={"M15":"Continuación tras ruptura y retesteo, sin scalping intravela","M30":"Retroceso de tendencia y recuperación de EMA21","H1":"Ruptura de compresión con objetivo medido","H4":"Swing de retroceso a estructura y ruptura de rango"}
def permitted(profile,kind):
    if profile.pending_only or profile.strategy=="PENDINGS":return kind!="RUNNER"
    if profile.strategy=="RUNNER":return kind=="RUNNER"
    return True
def proposals(symbol,profile,revision,bars,now):
    if not profile.enabled:return []
    d=indicators(bars,profile.frame,now);atr=d["atr14"];last=bars[-1];price=last.c
    if atr<=0:return []
    side=1 if d["ema21"]>d["ema50"] else -1 if d["ema21"]<d["ema50"] else 0
    if not side:return []
    frame=profile.frame;span=FRAMES[frame];out=[]
    def edge(seq):return max(b.h for b in seq) if side==1 else min(b.l for b in seq)
    def opposite(seq):return min(b.l for b in seq) if side==1 else max(b.h for b in seq)
    def add(kind,entry,stop,target,ttl):
        if not permitted(profile,kind):return
        r=side*(entry-stop);gain=side*(target-entry)
        if min(entry,stop,target)<=0 or r<atr*.3 or r>atr*4 or gain<r*profile.min_rr:return
        if kind=="LIMIT" and side*(price-entry)<atr*.12:return
        if kind=="STOP" and side*(entry-price)<atr*.1:return
        out.append(Proposal(symbol,revision,side,entry,stop,target,now+span*ttl,kind))
    vol=d["volume_ratio"] or 0
    if frame=="M15":
        pivot=edge(bars[-13:-1]);stop=opposite(bars[-5:])-side*atr*.1
        if side*(price-pivot)>0 and vol>=1.2:
            target=pivot+side*max(atr*2,abs(pivot-opposite(bars[-13:-1])))
            add("RUNNER",price,stop,target,1);add("LIMIT",pivot,stop,target,3)
        elif side*(pivot-price)>atr*.15 and vol>=1.05:
            add("STOP",pivot+side*atr*.12,stop,pivot+side*atr*3,2)
    elif frame=="M30":
        ema=d["ema21"];stop=opposite(bars[-8:])-side*atr*.15;target=edge(bars[-25:-1])
        touched=(last.l<=ema if side==1 else last.h>=ema)
        if touched and side*(last.c-last.o)>0 and side*(price-ema)>0:
            add("RUNNER",price,stop,target,2)
        add("LIMIT",ema,stop,target,4)
        pivot=edge(bars[-17:-1])
        if vol>=1.15 and side*(pivot-price)>0:
            add("STOP",pivot+side*atr*.12,stop,pivot+side*atr*3,3)
    elif frame=="H1":
        zone=bars[-13:-1];pivot=edge(zone);floor=opposite(zone);width=abs(pivot-floor)
        prev=mean(b.h-b.l for b in bars[-35:-13]);recent=mean(b.h-b.l for b in zone)
        stop=opposite(bars[-5:])-side*atr*.12
        if recent<=prev*.85 and width>atr:
            target=pivot+side*width
            add("STOP",pivot+side*atr*.15,stop,target,4)
            if side*(price-pivot)>0 and vol>=1.2:add("RUNNER",price,stop,target,2)
        if side*(price-pivot)>0:add("LIMIT",pivot,stop,pivot+side*width,4)
    else:
        pivot=edge(bars[-31:-1]);floor=opposite(bars[-12:])-side*atr*.15
        center=(d["ema21"]+d["ema50"])/2
        add("LIMIT",center,floor,pivot,6)
        width=abs(pivot-opposite(bars[-31:-1]))
        if vol>=1.1:
            add("STOP",pivot+side*atr*.15,floor,pivot+side*width,3)
            if side*(price-pivot)>0:add("RUNNER",price,floor,pivot+side*width,2)
    return out
