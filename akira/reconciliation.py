"""Broker reconciliation and expiry of owned pending orders, independent of inference."""
import time
from .broker import _LOCK
from .demo import MAGIC
from .order_journal import audit,begin_mutation,finish_mutation,reconcile
from .core import Profile
def maintain(gateway):
    if not gateway.armed:return []
    m=gateway._api();out=[]
    with _LOCK:
        if not m.initialize(timeout=4000):return [{"code":"MT5_DISCONNECTED"}]
        try:
            a=gateway._check(m,protect=True)
            if gateway.uncertain:
                gateway.invalidate_entries()
                state=reconcile(m,gateway.store,(a.login,a.server),MAGIC)
                if state["code"]!="RECONCILED":return [state]
                # Keep entries blocked until explicit authorization; no race with a queued review.
                return [{"code":"BROKER_RECONCILED_REAUTHORIZE"}]
            orders=m.orders_get()
            if orders is None:return [{"code":"RECONCILE_FAILED"}]
            intents,results,_=audit(gateway.store,(a.login,a.server))
            accepted={d["order"]:ident for ident,d in results.items() if d.get("code")=="DEMO_BROKER_ACCEPTED" and d.get("order")}
            now=time.time()
            for o in orders:
                if o.magic!=MAGIC or o.ticket not in accepted:continue
                rec=intents.get(accepted[o.ticket])
                if not rec or o.symbol!=rec.get("symbol") or o.comment!=rec["request"].get("comment"):continue
                expires=rec["request"].get("expiration")
                profile,_=gateway.core.profile(o.symbol)
                changed=not profile.enabled or (rec.get("profile") is not None and Profile(**rec["profile"])!=profile)
                if not changed and (not expires or now<expires):continue
                gateway._check(m)
                req={"action":m.TRADE_ACTION_REMOVE,"order":o.ticket,"symbol":o.symbol,"magic":MAGIC}
                ident=begin_mutation(gateway.store,(a.login,a.server),o.ticket,"cancel")
                gateway.uncertain=True
                result=m.order_send(req)
                if result is None:return out+[{"code":"CANCEL_UNKNOWN","ticket":o.ticket}]
                ok=result.retcode==m.TRADE_RETCODE_DONE
                row={"code":"EXPIRED_CANCELLED" if ok else "CANCEL_RECONCILE","ticket":o.ticket,"retcode":result.retcode}
                gateway.store.event("cancel_expired_result",row);out.append(row)
                finish_mutation(gateway.store,(a.login,a.server),ident,ok,row["code"])
                if ok:gateway.uncertain=False
                else:return out
            return out
        finally:m.shutdown()

def cancel_owned(gateway,ticket,expected):
    """Explicit cancellation, only own pending order, account identity checked again."""
    m=gateway._api()
    with _LOCK:
        if not m.initialize(timeout=4000):raise RuntimeError("MT5 desconectado")
        try:
            a=gateway._check(m)
            if tuple(expected)!=(*gateway.armed,gateway.armed_mode):raise RuntimeError("Cuenta cambió")
            orders=m.orders_get(ticket=int(ticket))
            if orders is None:raise RuntimeError("No se pudo consultar orden")
            if len(orders)!=1:return {"code":"PENDING_NOT_FOUND","ticket":ticket}
            o=orders[0];account=(a.login,a.server)
            intents,results,_=audit(gateway.store,account)
            accepted=[intents[k] for k,v in results.items() if v.get("order")==o.ticket and v.get("code")=="DEMO_BROKER_ACCEPTED"]
            if o.magic!=MAGIC or not any(x["symbol"]==o.symbol and x["request"].get("comment")==o.comment for x in accepted):raise RuntimeError("La orden no es propia de AKIRA")
            gateway._check(m);ident=begin_mutation(gateway.store,account,o.ticket,"cancel")
            gateway.uncertain=True
            res=m.order_send({"action":m.TRADE_ACTION_REMOVE,"order":o.ticket,"symbol":o.symbol,"magic":MAGIC})
            if res is None:return {"code":"CANCEL_UNKNOWN","ticket":ticket}
            ok=res.retcode==m.TRADE_RETCODE_DONE
            finish_mutation(gateway.store,account,ident,ok,"CANCELLED" if ok else "CANCEL_RECONCILE")
            if ok:gateway.uncertain=False
            return {"code":"CANCELLED" if ok else "CANCEL_RECONCILE","ticket":ticket,"retcode":res.retcode}
        finally:m.shutdown()

def cancel_all_owned(gateway,expected):
    """Only pending orders that have a matching accepted journal entry.
    Stop at uncertainty and recheck each ticket/account through cancel_owned.
    """
    if not gateway.core.paused():raise RuntimeError("Activa primero la pausa de emergencia")
    m=gateway._api()
    with _LOCK:
        if not m.initialize(timeout=4000):raise RuntimeError("MT5 desconectado")
        try:
            a=gateway._check(m)
            if tuple(expected)!=(*gateway.armed,gateway.armed_mode):raise RuntimeError("Cuenta cambió")
            orders=m.orders_get()
            if orders is None:raise RuntimeError("No se pudo consultar pendientes")
            intents,results,_=audit(gateway.store,(a.login,a.server))
            accepted={v["order"]:intents[k] for k,v in results.items() if v.get("code")=="DEMO_BROKER_ACCEPTED" and v.get("order")}
            tickets=[o.ticket for o in orders if o.magic==MAGIC and o.ticket in accepted and accepted[o.ticket]["symbol"]==o.symbol and accepted[o.ticket]["request"].get("comment")==o.comment]
        finally:m.shutdown()
    out=[]
    for ticket in tickets:
        if not gateway.core.paused() or gateway.uncertain:
            out.append({"code":"BATCH_CANCEL_INTERRUPTED","remaining":len(tickets)-len(out)});break
        result=cancel_owned(gateway,ticket,expected);out.append(result)
        if result["code"] not in ("CANCELLED","PENDING_NOT_FOUND"):break
    return out or [{"code":"NO_OWNED_PENDING"}]
