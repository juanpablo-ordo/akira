"""Final read-only entry check; account and broker state can still change after the check."""
from math import isfinite

def fingerprint(orders,positions):
    def one(r,kind):
        return (kind,int(r.ticket),str(r.symbol),int(r.type),float(r.price_open),float(r.sl),
                float(getattr(r,"tp",0)),float(r.volume_current if kind=="order" else r.volume),
                int(getattr(r,"identifier",0)),int(getattr(r,"magic",0)),str(getattr(r,"comment","")))
    return tuple(sorted([one(r,"order") for r in orders]+[one(r,"position") for r in positions]))

def quote_guard(p,tick,now,entry,sl,tp,dist,slip_price,atr):
    if not tick or not all(isfinite(x) for x in (tick.bid,tick.ask,tick.time)) or not 0<tick.bid<=tick.ask or not now-10<=tick.time<=now+2:
        return "FINAL_TICK_STALE"
    if atr is not None and (not isfinite(atr) or atr<=0 or tick.ask-tick.bid>atr*.15):return "LIVE_SPREAD_EXCESSIVE"
    q=tick.ask if p.side==1 else tick.bid
    if p.kind=="RUNNER":
        if abs(q-entry)>slip_price+1e-9:return "FINAL_PRICE_MOVED"
        # Validate stop and target against executable exit side.
        close=tick.bid if p.side==1 else tick.ask
        if min(p.side*(close-sl),p.side*(tp-close))<=dist:return "BROKER_STOP_DISTANCE"
    elif p.kind=="LIMIT" and p.side*(q-entry)<=dist:return "LIMIT_WRONG_SIDE"
    elif p.kind=="STOP" and p.side*(entry-q)<=dist:return "STOP_WRONG_SIDE"
    return None

