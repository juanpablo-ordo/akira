"""Count complete closed positions, not partial exits as separate losses."""
from datetime import datetime,timezone,timedelta
from math import isfinite
def streak(m,symbol,live_ids,now=None):
    now=now or datetime.now(timezone.utc)
    rows=m.history_deals_get(now-timedelta(days=30),now)
    if rows is None:raise RuntimeError("Historial de rachas no disponible")
    grouped={}
    for d in rows:
        if d.symbol==symbol and d.type in (m.DEAL_TYPE_BUY,m.DEAL_TYPE_SELL):
            grouped.setdefault(d.position_id,[]).append(d)
    closed=[]
    for pid,ds in grouped.items():
        if pid in live_ids:continue
        outs=[d for d in ds if d.entry in (m.DEAL_ENTRY_OUT,m.DEAL_ENTRY_OUT_BY,m.DEAL_ENTRY_INOUT)]
        if not outs:continue
        ins=[d for d in ds if d.entry==m.DEAL_ENTRY_IN]
        valid=bool(ins) and all(d.entry in (m.DEAL_ENTRY_IN,m.DEAL_ENTRY_OUT,m.DEAL_ENTRY_OUT_BY) for d in ds) and abs(sum(d.volume for d in ins)-sum(d.volume for d in outs))<1e-7
        net=sum(float(d.profit)+float(d.commission)+float(d.swap)+float(d.fee) for d in ds)
        closed.append((max(d.time for d in outs),net if valid and isfinite(net) else None))
    closed.sort(reverse=True,key=lambda x:x[0])
    n=0
    for t,net in closed:
        if net is None:return {"count":n,"last_close":closed[0][0],"complete":False}
        if net>=0:break
        n+=1
    return {"count":n,"last_close":closed[0][0] if closed else 0,"complete":True}
def blocked(data,limit,hours,now):
    if not limit:return False
    if not data["complete"] and data["count"]<limit:return True
    return data["count"]>=limit and now<data["last_close"]+hours*3600

