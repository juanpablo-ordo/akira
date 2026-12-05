"""Broker reconciliation and expiry of owned pending orders, independent of inference."""
import time
from .broker import _LOCK
from .demo import MAGIC
def maintain(gateway):
    if not gateway.armed or gateway.uncertain:return []
    m=gateway._api();out=[]
    with _LOCK:
        if not m.initialize(timeout=4000):return [{"code":"MT5_DISCONNECTED"}]
        try:
            a=gateway._check(m);orders=m.orders_get()
            if orders is None:return [{"code":"RECONCILE_FAILED"}]
            intents={};accepted={}
            for row in gateway.store.history(10000):
                d=row["payload"]
                if row["kind"]=="demo_intent" and d.get("account")==[a.login,a.server]:
                    intents[d.get("id")]=d
                if row["kind"]=="demo_result" and d.get("code")=="DEMO_BROKER_ACCEPTED" and d.get("order"):
                    accepted[d["order"]]=d.get("id")
            now=time.time()
            for o in orders:
                if o.magic!=MAGIC or o.ticket not in accepted:continue
                rec=intents.get(accepted[o.ticket])
                if not rec or o.symbol!=rec.get("symbol") or o.comment!=rec["request"].get("comment"):continue
                expires=rec["request"].get("expiration")
                if not expires or now<expires:continue
                gateway._check(m)
                req={"action":m.TRADE_ACTION_REMOVE,"order":o.ticket,"symbol":o.symbol,"magic":MAGIC}
                gateway.store.event("cancel_expired_intent",{"ticket":o.ticket})
                gateway.uncertain=True
                result=m.order_send(req)
                if result is None:return out+[{"code":"CANCEL_UNKNOWN","ticket":o.ticket}]
                ok=result.retcode==m.TRADE_RETCODE_DONE
                row={"code":"EXPIRED_CANCELLED" if ok else "CANCEL_RECONCILE","ticket":o.ticket,"retcode":result.retcode}
                gateway.store.event("cancel_expired_result",row);out.append(row)
                if ok:gateway.uncertain=False
                else:return out
            return out
        finally:m.shutdown()
