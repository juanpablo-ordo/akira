"""Durable broker intent reconciliation. Missing evidence is not a rejection."""
from datetime import datetime,timezone,timedelta
from uuid import uuid4

def audit(store,account):
    """Read complete relevant event history, not the last N chat/market events."""
    intents={};resolved={};mutations={};finished=set()
    for row in store.events_of(("demo_intent","demo_result","broker_reconciled","mutation_intent","mutation_result")):
        d=row["payload"];kind=row["kind"]
        if kind=="demo_intent" and d.get("account")==list(account):
            intents[d["id"]]={**d,"stamp":row["time"]}
        elif kind in ("demo_result","broker_reconciled") and d.get("id") in intents:
            if d.get("account") not in (None,list(account)):continue
            if d.get("code")=="DEMO_BROKER_ACCEPTED" and (d.get("order") or d.get("deal")):resolved[d["id"]]=d
            elif kind=="broker_reconciled" and d.get("code")=="BROKER_TERMINAL":resolved[d["id"]]=d
            elif kind=="demo_result" and d.get("code")=="BROKER_REJECTED" and not d.get("order") and not d.get("deal"):resolved[d["id"]]=d
        elif kind=="mutation_intent" and d.get("account")==list(account):mutations[d["id"]]=d
        elif kind=="mutation_result" and d.get("account")==list(account) and d.get("resolved"):finished.add(d["id"])
    return intents,resolved,{k:v for k,v in mutations.items() if k not in finished}

def reconcile(m,store,account,magic):
    intents,resolved,mutations=audit(store,account)
    orders=m.orders_get();positions=m.positions_get()
    if orders is None or positions is None:raise RuntimeError("MT5 no permite conciliar exposición")
    unresolved=[v for k,v in intents.items() if k not in resolved]
    if not unresolved and not mutations:return {"code":"RECONCILED","unresolved":[]}
    oldest=min([x["stamp"] for x in unresolved]+[x.get("stamp",0) for x in mutations.values()])
    begin=datetime.fromtimestamp(max(0,oldest-60),timezone.utc)
    end=datetime.now(timezone.utc)+timedelta(minutes=1)
    history=m.history_orders_get(begin,end);deals=m.history_deals_get(begin,end)
    if history is None or deals is None:return {"code":"HISTORY_UNAVAILABLE","unresolved":[x["id"] for x in unresolved]+list(mutations)}
    remaining=[]
    for x in unresolved:
        req=x["request"];comment=req["comment"];symbol=x["symbol"]
        def matches(r):
            return getattr(r,"magic",None)==magic and getattr(r,"symbol",None)==symbol and getattr(r,"comment",None)==comment
        found_orders={int(r.ticket):r for r in (*history,*orders) if matches(r)}
        found_deals=[r for r in deals if matches(r) or getattr(r,"order",None) in found_orders]
        # Multiple fills of the same order are allowed; multiple order IDs are ambiguous.
        ids=set(found_orders)|{int(r.order) for r in found_deals if getattr(r,"order",0)}
        if len(ids)==1:
            order=next(iter(ids));record=found_orders.get(order)
            terminal=record is not None and getattr(record,"state",None) in {getattr(m,"ORDER_STATE_REJECTED",-11),getattr(m,"ORDER_STATE_CANCELED",-12),getattr(m,"ORDER_STATE_EXPIRED",-13)}
            d={"id":x["id"],"account":list(account),"order":order,"deal":int(found_deals[0].ticket) if found_deals else 0,
               "code":"BROKER_TERMINAL" if terminal and not found_deals else "DEMO_BROKER_ACCEPTED","risk":x.get("risk",{})}
            store.event("broker_reconciled",d)
        else:remaining.append(x["id"])
    for ident,x in mutations.items():
        ticket=x["ticket"];kind=x["operation"]
        if kind=="cancel":
            done=not any(o.ticket==ticket for o in orders) and any(o.ticket==ticket and getattr(o,"state",None) in {getattr(m,"ORDER_STATE_CANCELED",-12),getattr(m,"ORDER_STATE_EXPIRED",-13),getattr(m,"ORDER_STATE_FILLED",-14)} for o in history)
        elif kind in ("partial","close"):
            matching=[d for d in deals if getattr(d,"position_id",None)==x["position_id"] and getattr(d,"comment",None)==x["comment"] and getattr(d,"magic",None)==magic and getattr(d,"entry",None)==getattr(m,"DEAL_ENTRY_OUT",-1)]
            done=bool(matching and 0<sum(d.volume for d in matching)<=x["volume"]+1e-7)
        else:
            pos=next((p for p in positions if p.ticket==ticket),None)
            done=bool(pos and abs(pos.sl-x["sl"])<=x["tolerance"] and abs(pos.tp-x["tp"])<=x["tolerance"])
            if pos is None:done=any(getattr(d,"position_id",None)==x.get("position_id") and getattr(d,"entry",None) in (getattr(m,"DEAL_ENTRY_OUT",-1),getattr(m,"DEAL_ENTRY_OUT_BY",-2)) for d in deals)
        if done:store.event("mutation_result",{"id":ident,"account":list(account),"resolved":True,"code":"BROKER_RECONCILED"})
        else:remaining.append(ident)
    return {"code":"RECONCILED" if not remaining else "UNRESOLVED_BROKER_INTENT","unresolved":remaining}

def begin_mutation(store,account,ticket,operation,**fields):
    import time
    ident=uuid4().hex
    store.event("mutation_intent",{"id":ident,"account":list(account),"ticket":int(ticket),"operation":operation,"stamp":time.time(),**fields})
    return ident
def finish_mutation(store,account,ident,resolved,code):
    store.event("mutation_result",{"id":ident,"account":list(account),"resolved":bool(resolved),"code":code})

