"""Verify a protective stop using broker profit estimates at the adverse exit.
Never loosen a stop; never claim a guaranteed fill price.
"""
from math import isfinite,ceil,floor

def net_at(calc,fx,stop,side,slip,cost):
    if side not in (-1,1) or not all(isfinite(v) for v in (stop,slip,cost)) or slip<0 or cost<0 or stop-side*slip<=0:return None
    try:
        gross=calc(stop-side*slip)
        if gross is None or not isfinite(gross):return None
        return fx.signed(gross)-cost
    except (ValueError,RuntimeError,TypeError,OverflowError):return None

def verified_stop(candidate,last,quote,side,tick,digits,minimum_distance,atr,goal,net):
    if candidate is None or side not in (-1,1):return None
    if not all(isfinite(v) for v in (candidate,last,quote,tick,minimum_distance,atr,goal)) or min(candidate,last,quote,tick,atr)<=0 or min(minimum_distance,goal)<0:return None
    # Keep a meaningful buffer rather than chase a monetary target right up to market.
    distance=max(minimum_distance+tick,atr*.25,tick)
    limit=quote-side*distance
    # Integer coordinate increases in the protective direction for either side.
    low=ceil(side*candidate/tick-1e-9)
    high=floor(side*limit/tick+1e-9)
    if low>high:return None
    def price(i):return round(side*i*tick,digits)
    def safe(i):
        v=net(price(i))
        return v is not None and isfinite(v) and v>=goal
    if not safe(low):
        if not safe(high):return None
        # Profit is monotonic with the exit price for a fixed broker position.
        while low<high:
            mid=(low+high)//2
            if safe(mid):high=mid
            else:low=mid+1
    x=price(low)
    if x<=0 or side*(x-last)<=tick*.5 or side*(quote-x)<=minimum_distance or side*(quote-x)+1e-9<distance or not safe(low):return None
    return x

