"""Event-based OHLC replay with explicit limitations; no lookahead; no automatic deployment."""
from dataclasses import replace
from math import isfinite
from statistics import mean
from .core import FRAMES
from .strategies import proposals

def replay_portfolio(symbol,profile,bars,spread_price=0.,slip_price=0.,commission_price=0.):
    if not all(isfinite(x) and x>=0 for x in (spread_price,slip_price,commission_price)):raise ValueError("Costes inválidos")
    if len(bars)<100:return {"status":"INSUFFICIENT_HISTORY","closed":0}
    if any(a.opened>=b.opened for a,b in zip(bars,bars[1:])):raise ValueError("Velas desordenadas")
    span=FRAMES[profile.frame];pending=None;active=None;trades=[];peak=equity=drawdown=0.;cooldown=0
    for i in range(50,len(bars)):
        b=bars[i];now=b.opened
        # Signals are generated from bars strictly earlier than the current bar.
        if pending and now>=pending.expires:pending=None
        if not pending and not active and now>=cooldown:
            try:choices=proposals(symbol,profile,1,bars[max(0,i-240):i],now)
            except ValueError:choices=[]
            choices=[p for p in choices if (abs(p.target-p.entry)-spread_price-commission_price)/(abs(p.entry-p.stop)+spread_price+slip_price+commission_price)>=profile.min_rr]
            if choices:pending=max(choices,key=lambda p:p.rr)
        if pending and active is None:
            p=pending;side=p.side;half=spread_price/2
            if p.kind=="RUNNER":entry=b.o+side*(half+slip_price)
            elif p.kind=="LIMIT":
                touched=b.l+half<=p.entry if side==1 else b.h-half>=p.entry
                entry=p.entry if touched else None
            else:
                touched=b.h+half>=p.entry if side==1 else b.l-half<=p.entry
                entry=(max(p.entry,b.o+half)+slip_price if side==1 else min(p.entry,b.o-half)-slip_price) if touched else None
            if entry is not None:
                pending=None
                if side*(entry-p.stop)>0 and side*(p.target-entry)>0:
                    active=(p,entry);last_fill=i
        if active:
            p,entry=active;side=p.side;half=spread_price/2
            hit_stop=b.l-half<=p.stop if side==1 else b.h+half>=p.stop
            hit_target=b.h-half>=p.target if side==1 else b.l+half<=p.target
            # Intrabar order unknown: stop takes precedence; target only credited on bars AFTER fill.
            if hit_stop or (hit_target and i!=last_fill):
                if hit_stop:exitprice=min(p.stop,b.o-half)-slip_price if side==1 else max(p.stop,b.o+half)+slip_price
                else:exitprice=p.target
                pnl=side*(exitprice-entry)-commission_price
                r=pnl/max(abs(entry-p.stop)+slip_price+commission_price,1e-12)
                trades.append({"kind":p.kind,"r":r,"pnl_price":pnl});equity+=r;peak=max(peak,equity);drawdown=max(drawdown,peak-equity)
                if r<0:cooldown=now+2*span
                active=None
    values=[t["r"] for t in trades];wins=[r for r in values if r>0];losses=[r for r in values if r<0]
    return {"status":"RESEARCH_ONLY","closed":len(values),"net_r":sum(values),"expectancy_r":mean(values) if values else None,
            "profit_factor":sum(wins)/-sum(losses) if losses else None,"max_drawdown_r":drawdown,"wins":len(wins),
            "pending_at_end":bool(pending),"open_at_end":bool(active),
            "limitations":"OHLC, sin secuencia de ticks, tamaño/margen, swap ni trailing. Unidades R, no dólares. No demuestra rentabilidad."}
def stress(symbol,profile,bars,spread,slip,commission):
    return {str(x):replay_portfolio(symbol,profile,bars,spread*x,slip*x,commission*x) for x in (1,1.5,2)}

