"""Conservative explicit budget estimates, in account USD per lot, not future guarantees."""
from math import isfinite
def cost_budget(commission,carry_daily,days):
    if not all(isfinite(v) and v>=0 for v in (commission,carry_daily,days)):raise ValueError("Costes inválidos")
    return commission+carry_daily*days
def stress_levels(side,kind,entry,stop,target,slip_price):
    if side not in (1,-1) or kind not in ("RUNNER","LIMIT","STOP") or not isfinite(slip_price) or slip_price<0:raise ValueError("Geometría inválida")
    e=entry+side*slip_price if kind in ("RUNNER","STOP") else entry
    s=stop-side*slip_price;t=target-side*slip_price
    if min(e,s,t)<=0 or side*(e-s)<=0 or side*(t-e)<=0:raise ValueError("Geometría neta inválida")
    return e,s,t

