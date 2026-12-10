"""Explicitly confirmed closes for reconciled AKIRA positions on the authorized account."""
import math
import time
from uuid import uuid4

from .broker import _LOCK
from .broker_result import mutation_outcome
from .connectivity import initialize
from .core import SYMBOLS
from .demo import MAGIC
from .order_journal import audit, begin_mutation, finish_mutation


def close_confirmed(gateway, expected, selected, authorization):
    api = gateway._api()
    results = []
    with _LOCK:
        if not initialize(api):
            raise RuntimeError("MT5 está desconectado")
        try:
            account = gateway._check(api)
            identity = (account.login, account.server, gateway.armed_mode)
            if tuple(expected) != identity or authorization is not gateway.authorization or authorization.is_set():
                raise RuntimeError("La cuenta o la autorización cambiaron. Actualiza las posiciones.")
            pair = identity[:2]
            intents, resolved, pending = audit(gateway.store, pair)
            own = {record["request"]["comment"]: record for record in intents.values()
                   if resolved.get(record["id"], {}).get("code") == "DEMO_BROKER_ACCEPTED"}
            if pending:
                raise RuntimeError("Hay una operación sin conciliar en MT5")
            history = gateway.store.events_of(("mutation_intent","mutation_result"))
            completed = {row["payload"]["id"] for row in history if row["kind"]=="mutation_result"
                         and row["payload"].get("account")==list(pair)
                         and row["payload"].get("code") in ("CLOSE_ACCEPTED","CLOSE_PARTIAL","BROKER_RECONCILED")}
            attempted = {(v.get("position_id"),v.get("volume")) for row in history
                         if row["kind"]=="mutation_intent" and (v:=row["payload"]).get("operation")=="close"
                         and v.get("account")==list(pair) and v["id"] in completed}
            for ticket, selected_row in selected.items():
                if authorization.is_set() or authorization is not gateway.authorization:
                    results.append("Autorización cancelada. Se detuvo el cierre.")
                    break
                gateway._check(api)
                matches = api.positions_get(ticket=ticket)
                if matches is None:
                    results.append("MT5 no devolvió las posiciones. Se detuvo el cierre.")
                    break
                if not matches:
                    results.append(f"{ticket} · La posición ya no está abierta.")
                    continue
                pos = matches[0]
                if pos.ticket != ticket or pos.symbol not in SYMBOLS or pos.magic!=MAGIC or pos.comment not in own:
                    results.append(f"{ticket} · La posición no pertenece a AKIRA.")
                    continue
                identifier = getattr(pos,"identifier",ticket)
                if (pos.symbol,identifier,pos.type,pos.volume)!=(selected_row["symbol"],selected_row["identifier"],selected_row["side"],selected_row["volume"]):
                    results.append(f"{ticket} · La posición cambió desde la confirmación.")
                    continue
                if (identifier,pos.volume) in attempted:
                    results.append(f"{ticket} · Ya se envió el cierre de este volumen.")
                    continue
                record = own[pos.comment]
                entry_order = resolved[record["id"]].get("order")
                deals = api.history_deals_get(position=identifier)
                if not entry_order or not deals or record["request"]["symbol"]!=pos.symbol or not any(d.entry==api.DEAL_ENTRY_IN for d in deals) or any(
                    d.entry not in (api.DEAL_ENTRY_IN,api.DEAL_ENTRY_OUT,api.DEAL_ENTRY_OUT_BY) or
                    (d.entry==api.DEAL_ENTRY_IN and d.order!=entry_order) for d in deals
                ) or not math.isclose(sum(d.volume if d.entry==api.DEAL_ENTRY_IN else -d.volume for d in deals),pos.volume,abs_tol=1e-8):
                    results.append(f"{ticket} · MT5 no confirmó el origen o volumen completo de la posición.")
                    continue
                tick, info = api.symbol_info_tick(pos.symbol), api.symbol_info(pos.symbol)
                if not tick or not info or not -2<=time.time()-tick.time<=10 or not 0<tick.bid<=tick.ask or not math.isfinite(tick.ask):
                    results.append(f"{ticket} · Sin cotización vigente.")
                    continue
                if pos.type not in (api.POSITION_TYPE_BUY,api.POSITION_TYPE_SELL) or not info.filling_mode&3:
                    results.append(f"{ticket} · El bróker no confirmó un modo de cierre compatible.")
                    continue
                buy = pos.type==api.POSITION_TYPE_SELL
                comment = "AC"+uuid4().hex[:20]
                request = dict(action=api.TRADE_ACTION_DEAL,position=ticket,symbol=pos.symbol,volume=pos.volume,
                               type=api.ORDER_TYPE_BUY if buy else api.ORDER_TYPE_SELL,price=tick.ask if buy else tick.bid,
                               deviation=int(record.get("slip_points",0)),magic=MAGIC,comment=comment,
                               type_filling=api.ORDER_FILLING_FOK if info.filling_mode&1 else api.ORDER_FILLING_IOC,
                               type_time=api.ORDER_TIME_GTC)
                check = api.order_check(request)
                if check is None or check.retcode!=0:
                    results.append(f"{ticket} · El bróker no aprobó el cierre previo.")
                    continue
                gateway._check(api)
                if authorization.is_set() or authorization is not gateway.authorization:
                    break
                ident = begin_mutation(gateway.store,pair,ticket,"close",proposal_id=record["id"],position_id=identifier,comment=comment,volume=pos.volume)
                gateway.uncertain=True
                try:
                    response=api.order_send(request)
                    outcome=mutation_outcome(api,response,partial=True)
                    partial=outcome=="ACCEPTED" and (response.retcode==getattr(api,"TRADE_RETCODE_DONE_PARTIAL",-1) or getattr(response,"volume",pos.volume)<pos.volume-1e-8)
                    code="CLOSE_PARTIAL" if partial else "CLOSE_"+outcome
                    finish_mutation(gateway.store,pair,ident,outcome!="UNKNOWN",code)
                except Exception:
                    gateway.invalidate_entries()
                    results.append(f"{ticket} · Resultado incierto. Concilia con MT5 antes de reintentar.")
                    break
                if outcome=="UNKNOWN":
                    gateway.invalidate_entries()
                    results.append(f"{ticket} · Sin confirmación del bróker. Concilia antes de reintentar.")
                    break
                gateway.uncertain=False
                results.append(f"{ticket} · "+("Cierre parcial confirmado." if partial else "Cierre confirmado por MT5." if outcome=="ACCEPTED" else "Cierre rechazado por MT5."))
        finally:
            api.shutdown()
    return results

