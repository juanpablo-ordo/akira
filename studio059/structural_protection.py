"""A confirmed swing pivot can tighten a profitable stop, never widen it."""
from math import isfinite
def pivot_stop(bars,side,atr,entry,opened):
    if side not in (-1,1) or not isfinite(atr) or atr<=0:return None
    seq=bars[-20:];values=[]
    for i in range(2,len(seq)-2):
        b=seq[i]
        if b.opened<opened:continue
        adjacent=seq[i-2:i]+seq[i+1:i+3]
        if side==1 and all(b.l<x.l for x in adjacent):values.append(b.l-atr*.15)
        if side==-1 and all(b.h>x.h for x in adjacent):values.append(b.h+atr*.15)
    valid=[v for v in values if side*(v-entry)>0]
    return (max(valid) if side==1 else min(valid)) if valid else None

