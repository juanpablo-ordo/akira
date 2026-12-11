"""Time/price buckets for actually observed venue events, not predicted liquidations."""
import math
def realized_grid(rows,now,minutes=60,columns=20,levels=16):
    valid=[]
    for r in rows:
        try:
            t,p,q=float(r["time"]),float(r["price"]),float(r["quantity"])
            if r.get("source")!="Bybit BTCUSDT" or not all(math.isfinite(x) for x in (t,p,q)) or not now-minutes*60<=t<=now or min(p,q)<=0:continue
            valid.append((t,p,q))
        except (ValueError,TypeError,KeyError):continue
    if not valid:return {"source":"Bybit BTCUSDT","status":"NO_EVENTS","grid":[]}
    low=min(x[1] for x in valid);high=max(x[1] for x in valid)
    if high==low:low*=.999;high*=1.001
    grid=[[0.0]*columns for _ in range(levels)]
    for t,p,q in valid:
        c=max(0,min(columns-1,int((t-(now-minutes*60))/(minutes*60)*columns)))
        r=max(0,min(levels-1,int((p-low)/(high-low)*levels)))
        grid[r][c]+=p*q
    return {"source":"Bybit BTCUSDT","status":"OBSERVED","grid":grid,"low":low,"high":high,"minutes":minutes,"events":len(valid)}

