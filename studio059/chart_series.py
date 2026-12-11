"""Causal historical indicator series. Oscillators and price overlays are separate."""
from .analytics import extra
from .core import FRAMES
def series(bars,frame,keys):
    output={k:[] for k in keys};span={'M1':60,'M5':300,'D1':86400,'W1':604800,**FRAMES}[frame]
    for i,b in enumerate(bars):
        if i<49:
            for k in keys:output[k].append(None)
            continue
        try:d=extra(bars[:i+1],frame,b.opened+span)
        except ValueError:d={}
        for k in keys:output[k].append(d.get(k))
    return output

