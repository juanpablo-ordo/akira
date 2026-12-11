"""Opt-in runner management rules. No broker access in this module."""
from math import floor,isfinite
def partial_volume(volume,minimum,step,pct):
    if not all(isfinite(x) and x>0 for x in (volume,minimum,step,pct)) or pct>75:return None
    raw=volume*pct/100
    if raw<minimum:return None
    v=round(minimum+floor((raw-minimum)/step+1e-9)*step,10)
    remaining=round(volume-v,10)
    if v<minimum or remaining<minimum or abs((remaining-minimum)/step-round((remaining-minimum)/step))>1e-6:return None
    return v
def extension(side,entry,stop,original_tp,current_tp,quote,atr,closed,ema21,ema50,adx,extra_atr):
    if not all(isfinite(x) for x in (entry,stop,original_tp,current_tp,quote,atr,closed,ema21,ema50,adx,extra_atr)):return None
    if side not in (-1,1) or atr<=0 or not 0<extra_atr<=1.5 or adx<25:return None
    if abs(current_tp-original_tp)>1e-7:return None
    distance=side*(original_tp-entry)
    if distance<=0 or side*(stop-entry)<=0 or side*(ema21-ema50)<=0:return None
    if side*(closed-entry)<distance*.75 or not 0<side*(original_tp-quote)<=atr*.75:return None
    return original_tp+side*extra_atr*atr

