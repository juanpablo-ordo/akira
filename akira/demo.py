"""Explicitly armed demo-only MT5 gateway, serialized with the read actor.
No real account order path. Unknown outcomes require manual reconciliation.
"""
import time, math
from dataclasses import replace
from .core import Proposal, Review, Core, protective_stop
from .broker import _LOCK
from .exposure import exposure
from .session_risk import session
from .core import SYMBOLS
from .order_journal import reconcile

MAGIC=502026

class DemoGateway:
    def __init__(self, core, store, api=None):
        self.core=core; self.store=store; self.api=api
        self.armed=None; self.uncertain=False
        # Restart never automatically re-arms.
    def _api(self):
        if self.api is not None:return self.api
        import MetaTrader5 as mt5
        return mt5
    def _account(self,m):
        a=m.account_info()
        if not a or a.trade_mode!=m.ACCOUNT_TRADE_MODE_DEMO or a.currency!="USD":
            raise RuntimeError("Solo se permite una cuenta demo USD")
        return a
    def arm(self):
        m=self._api()
        with _LOCK:
            if not m.initialize(timeout=4000):raise RuntimeError("MT5 no disponible")
            try:
                a=self._account(m);account=(a.login,a.server)
                self.armed=None;self.uncertain=True
                state=reconcile(m,self.store,account,MAGIC)
                if state["code"]!="RECONCILED":return {"status":"DEMO_BLOCKED",**state}
                self.armed=account;self.uncertain=False
                return {"status":"DEMO_ARMED","server":a.server,**state}
            finally:m.shutdown()
    def disarm(self):
        # Serialize permission changes against any in-flight broker send.
        with _LOCK:self.armed=None
    def _check(self,m):
        a=self._account(m)
        if self.armed!=(a.login,a.server) or self.uncertain:
            raise RuntimeError("Demo no autorizada o envío anterior incierto")
        return a
    def execute(self,p,review,evidence,commission_per_lot,slip_points):
        m=self._api()
        if not all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in (commission_per_lot,slip_points)):
            raise ValueError("Costes inválidos")
        with _LOCK:
            if not m.initialize(timeout=4000):raise RuntimeError("MT5 no disponible")
            reserved=False; attempted=False
            try:
                a=self._check(m)
                if not m.symbol_select(p.symbol,True):return {"code":"SYMBOL_UNAVAILABLE"}
                info=m.symbol_info(p.symbol);tick=m.symbol_info_tick(p.symbol)
                if not info or not tick or time.time()-tick.time>10 or tick.time>time.time()+2:
                    return {"code":"STALE_TICK"}
                orders=m.orders_get();positions=m.positions_get()
                if orders is None or positions is None:return {"code":"RECONCILE_FAILED"}
                # Independent symbols with shared risk, no opposing same-symbol entries.
                if any(x.symbol==p.symbol for x in (*orders,*positions)):return {"code":"SYMBOL_OCCUPIED"}
                try:external_risk,_=exposure(m,orders,positions,commission_per_lot,slip_points,SYMBOLS)
                except ValueError as e:return {"code":"EXPOSURE_UNVERIFIED","detail":str(e)}
                try:day=session(m)
                except Exception as e:return {"code":"DAILY_HISTORY_UNAVAILABLE","detail":str(e)[:150]}
                daily_loss=max(0,-day["net_usd"])
                for symbol,(ticket,closed) in day["last_loss"].items():self.core.record_loss(symbol,ticket,closed)
                if not a.trade_allowed or not a.trade_expert:return {"code":"TRADING_NOT_ALLOWED"}
                ask,bid=float(tick.ask),float(tick.bid)
                if not 0<bid<=ask:return {"code":"BAD_QUOTE"}
                unit=float(info.trade_tick_size)
                if not math.isfinite(unit) or unit<=0:return {"code":"BAD_TICK_SIZE"}
                point=float(info.point);dist=max(info.trade_stops_level,info.trade_freeze_level)*point
                # No change to reviewed proposal levels except quantization and market quote within tolerance.
                def quant(x):return round(round(x/unit)*unit,info.digits)
                price=quant(ask if p.side==1 else bid) if p.kind=="RUNNER" else quant(p.entry)
                sl,tp=quant(p.stop),quant(p.target)
                if p.kind=="RUNNER" and abs(price-p.entry)>max(unit,abs(p.entry-p.stop)*.1):
                    return {"code":"PRICE_MOVED"}
                if min(p.side*(price-sl),p.side*(tp-price))<=dist:return {"code":"BROKER_STOP_DISTANCE"}
                quote=ask if p.side==1 else bid
                if p.kind=="LIMIT" and p.side*(quote-price)<=dist:return {"code":"LIMIT_WRONG_SIDE"}
                if p.kind=="STOP" and p.side*(price-quote)<=dist:return {"code":"STOP_WRONG_SIDE"}
                dealtype=m.ORDER_TYPE_BUY if p.side==1 else m.ORDER_TYPE_SELL
                evaluated=replace(p,entry=price,stop=sl,target=tp)
                def calc(v,exit,loss):
                    x=m.order_calc_profit(dealtype,p.symbol,v,price,exit)
                    if x is None:raise RuntimeError("order_calc_profit failed")
                    cost=commission_per_lot*v
                    return -x+cost if loss else x-cost
                adverse=sl-p.side*slip_points*point
                risk=self.core.reserve(evaluated,time.time(),review,evidence,lambda v:calc(v,adverse,True),
                    lambda v:calc(v,tp,False),info.volume_min,info.volume_step,info.volume_max,a.equity,external_risk=external_risk,daily_loss=daily_loss)
                if risk["code"]!="SIM_RESERVED":return risk
                reserved=True
                volume=risk["volume"]
                margin=m.order_calc_margin(dealtype,p.symbol,volume,price)
                if margin is None or not math.isfinite(margin) or margin>a.margin_free*.8:return {"code":"MARGIN_LOW"}
                if p.kind=="RUNNER":
                    typ=dealtype; action=m.TRADE_ACTION_DEAL
                    mask=int(info.filling_mode)
                    if mask&2: filling=m.ORDER_FILLING_IOC
                    elif mask&1:filling=m.ORDER_FILLING_FOK
                    else:return {"code":"FILLING_UNSUPPORTED"}
                else:
                    typ={("LIMIT",1):m.ORDER_TYPE_BUY_LIMIT,("LIMIT",-1):m.ORDER_TYPE_SELL_LIMIT,
                         ("STOP",1):m.ORDER_TYPE_BUY_STOP,("STOP",-1):m.ORDER_TYPE_SELL_STOP}[p.kind,p.side]
                    action=m.TRADE_ACTION_PENDING;filling=m.ORDER_FILLING_RETURN
                req={"action":action,"symbol":p.symbol,"volume":volume,"type":typ,"price":price,"sl":sl,"tp":tp,
                     "deviation":int(slip_points),"magic":MAGIC,"comment":"AK"+p.id[:20],"type_filling":filling,
                     "type_time":m.ORDER_TIME_GTC if p.kind=="RUNNER" else m.ORDER_TIME_SPECIFIED}
                if p.kind!="RUNNER":req["expiration"]=int(p.expires)
                check=m.order_check(req)
                if check is None or check.retcode!=0:return {"code":"BROKER_CHECK_REJECTED","detail":getattr(check,"comment","unknown")}
                # Last authorization/revision check; config changes serialize via core lock.
                with self.core._lock:
                    self._check(m)
                    profile,rev=self.core.profile(p.symbol)
                    if not profile.enabled or self.core.snapshot()["paused"] or rev!=p.revision or time.time()>=min(p.expires,review.valid_until):
                        return {"code":"STALE_AUTHORIZATION"}
                    self.store.event("demo_intent",{"id":p.id,"symbol":p.symbol,"request":req,"account":[a.login,a.server],"frame":profile.frame,"profile":vars(profile),"commission_per_lot":commission_per_lot,"review_valid_until":review.valid_until})
                    attempted=True; self.uncertain=True
                    result=m.order_send(req)
                    if result is None:return {"code":"UNKNOWN_NO_RETRY","id":p.id}
                    accepted=result.retcode in (m.TRADE_RETCODE_DONE,m.TRADE_RETCODE_PLACED,m.TRADE_RETCODE_DONE_PARTIAL)
                    row={"code":"DEMO_BROKER_ACCEPTED" if accepted else "DEMO_BROKER_RESULT_RECONCILE",
                         "id":p.id,"account":[a.login,a.server],"retcode":result.retcode,"order":int(result.order),"deal":int(result.deal),"risk":risk}
                    self.store.event("demo_result",row)
                    # Only a definitive accepted broker reply clears uncertainty; never retry a timeout.
                    if accepted and (row["order"] or row["deal"]):self.uncertain=False
                    return row
            finally:
                if reserved:self.core.release(p.id)
                m.shutdown()
