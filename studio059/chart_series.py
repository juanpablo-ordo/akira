"""Causal historical indicator series. Oscillators and price overlays are separate."""
from .analytics import extra
from .core import FRAMES
from .market import indicators
from functools import lru_cache
def series(bars,frame,keys):
    return {k:list(values) for k,values in cached_series(tuple(bars),frame,tuple(keys)).items()}

@lru_cache(maxsize=32)
def cached_series(bars,frame,keys):
    output={k:[] for k in keys};span={'M1':60,'M5':300,'D1':86400,'W1':604800,**FRAMES}[frame]
    for i,b in enumerate(bars):
        if i<49:
            for k in keys:output[k].append(None)
            continue
        try:d=(extra if any(k in ('adx14_simple','support20','resistance20','vwap20') for k in keys) else indicators)(bars[:i+1],frame,b.opened+span)
        except ValueError:d={}
        for k in keys:output[k].append(d.get(k))
    return output

