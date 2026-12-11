"""Additional chart indicators and conservative causal replay."""
from statistics import mean
from dataclasses import replace
from .market import indicators,candidate
from .core import FRAMES

def extra(bars,frame,now):
    d=indicators(bars,frame,now)
    v=sum(b.v for b in bars[-20:])
    d["vwap20"]=sum((b.h+b.l+b.c)/3*b.v for b in bars[-20:])/v if v else None
    pos=[]; neg=[]; tr=[]
    for a,b in zip(bars,bars[1:]):
        u=b.h-a.h; n=a.l-b.l
        pos.append(u if u>max(n,0) else 0)
        neg.append(n if n>max(u,0) else 0)
        tr.append(max(b.h-b.l,abs(b.h-a.c),abs(b.l-a.c)))
    dx=[]
    for i in range(14,len(tr)+1):
        t=sum(tr[i-14:i]); p=sum(pos[i-14:i]); n=sum(neg[i-14:i])
        if t and p+n: dx.append(100*abs(p-n)/(p+n))
        else: dx.append(0)
    d["adx14_simple"]=mean(dx[-14:])
    d["support20"]=min(b.l for b in bars[-20:])
    d["resistance20"]=max(b.h for b in bars[-20:])
    return d

def replay(symbol,profile,bars,cost_price=0.0):
    """Price-distance units, not USD. Enter at next bar open; stop-first ambiguous candles."""
    if cost_price<0: raise ValueError("Coste inválido")
    span=FRAMES[profile.frame]; active=None; pnls=[]; equity=peak=dd=0.0
    for i in range(50,len(bars)):
        b=bars[i]
        if active is None:
            p=candidate(symbol,replace(profile,pending_only=False),1,bars[:i],b.opened)
            if p:
                entry=b.o
                if p.side*(entry-p.stop)>0 and p.side*(p.target-entry)>0:
                    active=(p.side,entry,p.stop,p.target)
        if active:
            side,entry,stop,target=active
            stophit=b.l<=stop if side==1 else b.h>=stop
            targethit=b.h>=target if side==1 else b.l<=target
            if stophit or targethit:
                if stophit:
                    exitprice=min(stop,b.o) if side==1 else max(stop,b.o)
                else: exitprice=target
                pnl=side*(exitprice-entry)-cost_price
                pnls.append(pnl); equity+=pnl; peak=max(peak,equity); dd=max(dd,peak-equity); active=None
    wins=[p for p in pnls if p>0]; losses=[p for p in pnls if p<0]
    return {"closed":len(pnls),"wins":len(wins),"net_price_units":sum(pnls),"max_drawdown_price_units":dd,
            "profit_factor":sum(wins)/-sum(losses) if losses else None,"open_excluded":active is not None,
            "limitation":"Sin calibración, sin lote/divisa/margen, sin fills intrabar ni gestión dinámica. No certifica rentabilidad."}

