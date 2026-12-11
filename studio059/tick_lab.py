"""Historical bid/ask replay. Research only; no hypothetical broker fills presented as facts."""
from dataclasses import dataclass
from math import isfinite
from statistics import mean
from .core import FRAMES
from .strategies import proposals
@dataclass(frozen=True)
class Tick:
    ms:int
    bid:float
    ask:float
    def __post_init__(self):
        if not all(isfinite(x) for x in (self.ms,self.bid,self.ask)) or not 0<self.bid<=self.ask:raise ValueError("Invalid tick")
def replay_ticks(symbol,profile,bars,ticks,slip=0.,commission=0.,carry_daily=0.):
    if not all(isfinite(x) and x>=0 for x in (slip,commission,carry_daily)):raise ValueError("Costes inválidos")
    if len(bars)<50 or len(ticks)<2:return {"status":"INSUFFICIENT_HISTORY"}
    if any(a.ms>b.ms for a,b in zip(ticks,ticks[1:])):raise ValueError("Ticks desordenados")
    if any(a.opened>=b.opened for a,b in zip(bars,bars[1:])):raise ValueError("Velas desordenadas")
    span=FRAMES[profile.frame];idx=0;last_signal=None;pending=None;active=None;trades=[];cooldown=0;gaps=0;last_ms=None
    for t in ticks:
        now=t.ms/1000
        if last_ms is not None and t.ms-last_ms>span*1000:gaps+=1
        last_ms=t.ms
        while idx<len(bars) and bars[idx].opened+span<=now:idx+=1
        if pending and now>=pending.expires:pending=None
        if not active and not pending and idx>=50 and idx!=last_signal and now>=cooldown:
            last_signal=idx
            try:options=proposals(symbol,profile,1,bars[max(0,idx-240):idx],now)
            except ValueError:options=[]
            valid=[]
            for p in options:
                quote=t.ask if p.side==1 else t.bid
                if p.kind=="LIMIT" and p.side*(quote-p.entry)<=0:continue
                if p.kind=="STOP" and p.side*(p.entry-quote)<=0:continue
                if p.kind=="RUNNER" and abs(quote-p.entry)>abs(p.entry-p.stop)*.1:continue
                r=abs(p.entry-p.stop)+slip+commission
                g=abs(p.target-p.entry)-slip-commission
                if g/r>=profile.min_rr:valid.append(p)
            if valid:pending=max(valid,key=lambda p:p.rr)
        if pending and not active:
            p=pending;q=t.ask if p.side==1 else t.bid
            touched=p.kind=="RUNNER" or (p.kind=="LIMIT" and p.side*(q-p.entry)<=0) or (p.kind=="STOP" and p.side*(q-p.entry)>=0)
            if touched:
                entry=p.entry if p.kind=="LIMIT" else q+p.side*slip
                pending=None
                # A gap through the planned stop is a potential loss, not a free skipped fill.
                active=(p,entry,now,max(abs(entry-p.stop)+slip+commission,1e-12))
        if active:
            p,entry,opened,risk=active;q=t.bid if p.side==1 else t.ask
            stopped=p.side*(q-p.stop)<=0;target=p.side*(q-p.target)>=0
            if stopped or target:
                fill=q-p.side*slip if stopped else p.target
                carry=carry_daily*max(0,now-opened)/86400
                pnl=p.side*(fill-entry)-commission-carry
                trades.append({"kind":p.kind,"opened":opened,"closed":now,"r":pnl/risk,"net_price":pnl,"spread_at_exit":t.ask-t.bid,"carry_proxy":carry,"exit":"SL" if stopped else "TP"})
                if pnl<0:cooldown=(int(now/900)+2)*900
                active=None
    vals=[r["r"] for r in trades];eq=peak=dd=0.
    for v in vals:eq+=v;peak=max(peak,eq);dd=max(dd,peak-eq)
    loss=sum(-v for v in vals if v<0)
    return {"status":"RESEARCH_ONLY","tick_count":len(ticks),"from":ticks[0].ms/1000,"to":ticks[-1].ms/1000,"gaps_over_frame":gaps,
            "closed":len(vals),"net_r":sum(vals),"expectancy_r":mean(vals) if vals else None,"drawdown_r":dd,
            "profit_factor":sum(v for v in vals if v>0)/loss if loss else None,"open_at_end":bool(active),"pending_at_end":bool(pending),
            "trades":trades,"note":"Bid/ask históricos, fills modelados, no profundidad/cola real ni margen, rollover prorrateado como aproximación; no reproduce revisión IA o trailing."}

