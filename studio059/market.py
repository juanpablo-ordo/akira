"""Causal indicators on explicitly closed bars. Research hypothesis, not validated returns."""
from dataclasses import dataclass
from math import isfinite
from statistics import mean, pstdev
from .core import FRAMES, Proposal

@dataclass(frozen=True)
class Bar:
    opened: int
    o: float
    h: float
    l: float
    c: float
    v: float
    def __post_init__(self):
        if not all(isfinite(x) for x in (self.opened,self.o,self.h,self.l,self.c,self.v)):
            raise ValueError("Vela no finita")
        if self.l <= 0 or self.v < 0 or self.l > min(self.o,self.c) or self.h < max(self.o,self.c):
            raise ValueError("Vela inválida")

def ema(seq, n):
    value = mean(seq[:n])
    for x in seq[n:]:
        value += (x-value)*2/(n+1)
    return value

def indicators(bars, frame, now):
    span = {'M1':60,'M5':300,'D1':86400,'W1':604800,**FRAMES}[frame]
    if any(b.opened+span > now for b in bars):
        raise ValueError("Vela abierta")
    if len(bars)<50 or any(b.opened <= a.opened for a,b in zip(bars,bars[1:])):
        raise ValueError("Historial insuficiente o desordenado")
    if now-(bars[-1].opened+span) >= span*2:
        raise ValueError("Datos vencidos")
    c = [b.c for b in bars]
    moves = [b-a for a,b in zip(c,c[1:])][-14:]
    up = mean(max(0,x) for x in moves); down = mean(max(0,-x) for x in moves)
    rsi = 50 if not up and not down else 100 if not down else 100-100/(1+up/down)
    tr = [max(b.h-b.l, abs(b.h-a.c),abs(b.l-a.c)) for a,b in zip(bars,bars[1:])]
    center=mean(c[-20:]); width=2*pstdev(c[-20:])
    basevol=mean(b.v for b in bars[-21:-1])
    return {"ema21":ema(c,21),"ema50":ema(c,50),"rsi14":rsi,"atr14":mean(tr[-14:]),
            "sma20":center,"bollinger_upper":center+width,"bollinger_lower":center-width,
            "macd":ema(c,12)-ema(c,26),"volume_ratio":bars[-1].v/basevol if basevol else None,
            "close":c[-1],"closed_at":bars[-1].opened+span}

def candidate(symbol, profile, revision, bars, now, higher=None):
    """Momentum hypothesis; actual broker spread, liquidity and review still required."""
    if not profile.enabled:
        return None
    d=indicators(bars,profile.frame,now)
    atr=d["atr14"]; last=bars[-1]
    if atr<=0 or d["volume_ratio"] is None or d["volume_ratio"]<1.1:
        return None
    prior=bars[-11:-1]
    if last.c>max(b.h for b in prior) and d["ema21"]>d["ema50"]:
        side=1; stop=min(b.l for b in bars[-4:])
    elif last.c<min(b.l for b in prior) and d["ema21"]<d["ema50"]:
        side=-1; stop=max(b.h for b in bars[-4:])
    else:
        return None
    if higher is not None and side*(higher["ema21"]-higher["ema50"])<0:
        return None
    kind="STOP" if profile.pending_only else "RUNNER"
    entry=last.c+side*atr*0.15 if kind=="STOP" else last.c
    risk=side*(entry-stop)
    if risk<=0 or risk>3*atr:
        return None
    target=entry+side*risk*max(profile.min_rr,2)
    if min(entry,stop,target)<=0:
        return None
    return Proposal(symbol,revision,side,entry,stop,target,now+FRAMES[profile.frame],kind)
