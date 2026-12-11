"""MT5 gateway for demo and real USD accounts; explicit account-specific authorization.
Unknown outcomes require reconciliation. Legacy journal names retained for compatibility.
"""
import time, math
from threading import Event
from dataclasses import replace
from .core import Proposal, Review, Core, protective_stop
from .broker import _LOCK
from .connectivity import initialize
from .exposure import exposure
from .session_risk import session
from .core import SYMBOLS
from .order_journal import reconcile,audit
from .broker_result import classify
from .account_policy import identity,capital_budget
from .adaptive import features,risk_factor
from .costs import cost_budget,stress_levels
from .position_limits import check_layers
from .loss_streak import streak,blocked
from .currency import conversion
from .financing import budget as carry_budget
from .final_check import fingerprint,quote_guard

MAGIC=502026

class DemoGateway:
    def __init__(self, core, store, api=None):
        self.core=core; self.store=store; self.api=api
        self.armed=None; self.armed_mode=None; self.armed_currency=None; self.uncertain=False
        self.authorization=Event();self.authorization.set()
        # Restart never automatically re-arms.
    def _api(self):
        raise RuntimeError("Las órdenes y los cambios de stop pertenecen al motor principal de Akira 1.")
    def _account(self,m):
        a=m.account_info()
        identity(m,a)
        return a
    def invalidate_entries(self):
        self.authorization.set()
    def arm(self,expected=None,real_confirmed=False,expected_currency="USD"):
        self.invalidate_entries()
        m=self._api()
        with _LOCK:
            if not initialize(m):raise RuntimeError("MT5 no disponible")
            try:
                a=self._account(m);actual=identity(m,a);account=actual[:2]
                self.armed=None;self.armed_mode=None;self.uncertain=True
                if expected is None or tuple(expected)!=actual:raise RuntimeError("La cuenta cambió; actualiza MT5 y confirma nuevamente")
                if a.currency!=expected_currency:raise RuntimeError("Moneda de cuenta cambió; vuelve a confirmar")
                fx=conversion(m,a.currency)
                if actual[2]=="REAL" and not real_confirmed:raise RuntimeError("Cuenta real requiere autorización explícita")
                state=reconcile(m,self.store,account,MAGIC)
                self.armed=account;self.armed_mode=actual[2];self.armed_currency=a.currency
                self.uncertain=state["code"]!="RECONCILED"
                if not self.uncertain:self.authorization=Event()
                return {"status":"PROTECTION_ONLY" if self.uncertain else "ACCOUNT_ARMED","mode":self.armed_mode,"server":a.server,"currency":a.currency,"fx":vars(fx),**state}
            finally:m.shutdown()
    def disarm(self):
        self.invalidate_entries()
        # Serialize permission changes against any in-flight broker send.
        with _LOCK:self.armed=None;self.armed_mode=None;self.armed_currency=None
    def _check(self,m,protect=False):
        a=self._account(m)
        if not self.armed or (*self.armed,self.armed_mode)!=identity(m,a) or (self.armed_currency or "USD")!=a.currency:
            self.invalidate_entries();self.armed=None;self.armed_mode=None;raise RuntimeError("Cuenta MT5 cambió o no está autorizada")
        if self.uncertain and not protect:raise RuntimeError("Envío anterior incierto")
        return a
    def execute(self,p,review,evidence,commission_per_lot,slip_points,expected=None,permit=None,authorization=None):
        authorization=self.authorization if authorization is None else authorization
        def revoked():return authorization is not self.authorization or authorization.is_set()
        m=self._api()
        if not all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in (commission_per_lot,slip_points)):
            raise ValueError("Costes inválidos")
        with _LOCK:
            if not initialize(m):raise RuntimeError("MT5 no disponible")
            reserved=False; attempted=False
            try:
                if revoked():return {"code":"AUTHORIZATION_CHANGED"}
                if self.core.paused() or (permit is not None and permit.is_set()):return {"code":"ENTRIES_PAUSED"}
                a=self._check(m)
                if expected is None or tuple(expected)!=identity(m,a):return {"code":"ACCOUNT_CHANGED"}
                if not m.symbol_select(p.symbol,True):return {"code":"SYMBOL_UNAVAILABLE"}
                try:fx=conversion(m,a.currency)
                except Exception as exc:return {"code":"FX_UNAVAILABLE","detail":str(exc)[:200]}
                info=m.symbol_info(p.symbol);tick=m.symbol_info_tick(p.symbol)
                if not info or not tick or time.time()-tick.time>10 or tick.time>time.time()+2:
                    return {"code":"STALE_TICK"}
                orders=m.orders_get();positions=m.positions_get()
                if orders is None or positions is None:return {"code":"RECONCILE_FAILED"}
                fingerprint0=fingerprint(orders,positions)
                profile,_=self.core.profile(p.symbol)
                intents,results,_=audit(self.store,(a.login,a.server))
                guard=check_layers(m,a,p,profile,orders,positions,intents,results,MAGIC)
                if guard:return guard
                if profile.streak_limit:
                    try:st=streak(m,p.symbol,{getattr(x,"identifier",x.ticket) for x in positions})
                    except Exception:return {"code":"STREAK_HISTORY_UNAVAILABLE"}
                    if blocked(st,profile.streak_limit,profile.streak_pause_hours,time.time()):return {"code":"LOSS_STREAK_PAUSE","streak":st,"limit":profile.streak_limit,"hours":profile.streak_pause_hours}
                try:
                    costs={}
                    for s in {x.symbol for x in (*orders,*positions)} & set(SYMBOLS):
                        prof,_=self.core.profile(s);spec=m.symbol_info(s);quote0=m.symbol_info_tick(s)
                        if prof.broker_swap and (not spec or not quote0):raise ValueError("Contrato swap no disponible")
                        costs[s]=commission_per_lot+carry_budget(m,spec,prof,fx,quote0.bid if quote0 else 0)
                    external_risk,by_symbol=exposure(m,orders,positions,commission_per_lot,slip_points,SYMBOLS,costs,fx=fx)
                except Exception as e:return {"code":"EXPOSURE_UNVERIFIED","detail":str(e)[:160]}
                try:day=session(m)
                except Exception as e:return {"code":"DAILY_HISTORY_UNAVAILABLE","detail":str(e)[:150]}
                daily_loss=max(0,-fx.signed(day["net_usd"]))
                for symbol,(ticket,closed) in day["last_loss"].items():self.core.record_loss(symbol,ticket,closed)
                if not a.trade_allowed or not a.trade_expert:return {"code":"TRADING_NOT_ALLOWED"}
                if getattr(info,"trade_mode",None) in (getattr(m,"SYMBOL_TRADE_MODE_DISABLED",-100),getattr(m,"SYMBOL_TRADE_MODE_CLOSEONLY",-101)):return {"code":"SYMBOL_ENTRY_DISABLED"}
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
                profile,_=self.core.profile(p.symbol)
                try:
                    adverse_entry,adverse,net_target=stress_levels(p.side,p.kind,price,sl,tp,slip_points*point)
                except ValueError:return {"code":"INVALID_NET_GEOMETRY"}
                try:carry=carry_budget(m,info,profile,fx,price,p.side);cost_per_lot=commission_per_lot+carry
                except Exception as e:return {"code":"SWAP_ESTIMATE_UNAVAILABLE","detail":str(e)[:200]}
                def calc(v,exit,loss):
                    x=m.order_calc_profit(dealtype,p.symbol,v,adverse_entry,exit)
                    if x is None:raise RuntimeError("order_calc_profit failed")
                    cost=cost_per_lot*v;x=fx.signed(x)
                    return -x+cost if loss else x-cost
                quality=evidence.get("quality",{})
                atr=quality.get("local",{}).get("atr14")
                if atr is not None and (not math.isfinite(atr) or atr<=0 or ask-bid>atr*.15):return {"code":"LIVE_SPREAD_EXCESSIVE","spread":ask-bid,"atr":atr}
                factor=risk_factor(profile,quality)
                cap=min(capital_budget(a,self.armed_mode,external_risk,daily_loss,fx.lower),profile.risk_usd*factor)
                risk=self.core.reserve(evaluated,time.time(),review,evidence,lambda v:calc(v,adverse,True),
                    lambda v:calc(v,net_target,False),info.volume_min,info.volume_step,info.volume_max,a.equity*fx.lower,external_risk=external_risk,daily_loss=daily_loss,account_cap=cap,symbol_loss=max(0,-fx.signed(day["by_symbol"].get(p.symbol,0))),symbol_exposure=by_symbol.get(p.symbol,0))
                risk={**risk,"currency":"USD","account_currency":a.currency,"fx":vars(fx),"cost_assumptions":{"commission_usd_per_lot":commission_per_lot,"carry_usd_per_lot_day":profile.carry_usd_per_lot_day,"carry_budget_days":profile.carry_budget_days,"carry_budget_usd_per_lot":carry,"broker_swap":profile.broker_swap,"slip_points_each_market_fill":slip_points,"adverse_entry":adverse_entry,"adverse_stop":adverse,"adverse_target":net_target,"volatility_factor":factor}}
                if risk["code"]!="SIM_RESERVED":return risk
                reserved=True
                volume=risk["volume"]
                margin=m.order_calc_margin(dealtype,p.symbol,volume,price)
                if margin is None or not math.isfinite(margin) or margin>a.margin_free*.8:return {"code":"MARGIN_LOW"}
                if self.armed_mode=="REAL" and a.equity<3*(a.margin+margin):return {"code":"REAL_MARGIN_LEVEL_LOW"}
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
                    live_account=self._check(m)
                    profile,rev=self.core.profile(p.symbol)
                    if revoked():return {"code":"AUTHORIZATION_CHANGED"}
                    if not profile.enabled or self.core.paused() or (permit is not None and permit.is_set()) or rev!=p.revision or time.time()>=min(p.expires,review.valid_until):
                        return {"code":"STALE_AUTHORIZATION"}
                    # Re-read mutable state after order_check; never send using an obsolete risk reservation.
                    live_orders=m.orders_get();live_positions=m.positions_get()
                    if live_orders is None or live_positions is None:return {"code":"RECONCILE_FAILED"}
                    if fingerprint(live_orders,live_positions)!=fingerprint0:return {"code":"FINAL_EXPOSURE_CHANGED"}
                    fresh_tick=m.symbol_info_tick(p.symbol)
                    failure=quote_guard(p,fresh_tick,time.time(),price,sl,tp,dist,slip_points*point,atr)
                    if failure:return {"code":failure}
                    try:
                        live_fx=conversion(m,live_account.currency)
                        live_external,live_by_symbol=exposure(m,live_orders,live_positions,commission_per_lot,slip_points,SYMBOLS,costs,fx=live_fx)
                        live_day=session(m);live_loss=max(0,-live_fx.signed(live_day["net_usd"]))
                        if live_day["last_loss"]!=day["last_loss"]:return {"code":"FINAL_HISTORY_CHANGED"}
                        # Recalculate the original fixed-volume net estimate with the latest FX bound.
                        l=m.order_calc_profit(dealtype,p.symbol,volume,adverse_entry,adverse)
                        g=m.order_calc_profit(dealtype,p.symbol,volume,adverse_entry,net_target)
                        if l is None or g is None or not all(math.isfinite(x) for x in (l,g)):return {"code":"BROKER_CALC_FAILED"}
                        new_loss=-live_fx.signed(l)+cost_per_lot*volume
                        new_gain=live_fx.signed(g)-cost_per_lot*volume
                        limits=self.core.snapshot()
                        available=min(capital_budget(live_account,self.armed_mode,live_external,live_loss,live_fx.lower),profile.risk_usd*factor,
                                      limits["global_limit"]-live_external,limits["daily_limit"]-live_loss-live_external,
                                      live_account.equity*live_fx.lower*profile.capital_pct/100-live_by_symbol.get(p.symbol,0))
                        sym_risk=live_by_symbol.get(p.symbol,0)
                        if profile.risk_pct>0:available=min(available,live_account.equity*live_fx.lower*profile.risk_pct/100)
                        if profile.max_positions>1:available=min(available,profile.risk_usd/profile.max_positions,profile.risk_usd-sym_risk)
                        if profile.symbol_daily_loss>0:available=min(available,profile.symbol_daily_loss-max(0,-live_fx.signed(live_day["by_symbol"].get(p.symbol,0)))-sym_risk)
                        if profile.symbol_exposure_cap>0:available=min(available,profile.symbol_exposure_cap-sym_risk)
                        if p.kind=="RUNNER":available=min(available,profile.risk_usd*profile.runner_budget_pct/100)
                        if not 0<new_loss<=available or new_gain/new_loss<profile.min_rr or new_gain<profile.min_net_goal:
                            return {"code":"FINAL_RISK_CHANGED","risk":new_loss,"effective":max(0,available)}
                        if margin>live_account.margin_free*.8 or (self.armed_mode=="REAL" and live_account.equity<3*(live_account.margin+margin)):return {"code":"MARGIN_LOW"}
                        risk={**risk,"final_risk_usd":new_loss,"final_reward_usd":new_gain,"final_effective_usd":available}
                    except Exception as exc:return {"code":"FINAL_RISK_UNVERIFIED","detail":str(exc)[:160]}
                    intents,_,_=audit(self.store,(a.login,a.server))
                    if p.id in intents:return {"code":"PROPOSAL_ALREADY_ATTEMPTED","id":p.id}
                    self.store.event("demo_intent",{"risk":risk,"id":p.id,"symbol":p.symbol,"request":req,"account":[a.login,a.server],"account_mode":self.armed_mode,"account_currency":a.currency,"frame":p.frame or profile.frame,"kind":p.kind,"features":features(p,quality),"profile":vars(profile),"commission_per_lot":commission_per_lot,"carry_budget_usd_per_lot":carry,"slip_points":slip_points,"review_valid_until":review.valid_until})
                    # The final quote must still be current after disk I/O.
                    final_tick=m.symbol_info_tick(p.symbol)
                    failure=quote_guard(p,final_tick,time.time(),price,sl,tp,dist,slip_points*point,atr)
                    if failure:
                        self.store.event("demo_result",{"code":"BROKER_REJECTED","id":p.id,"account":[a.login,a.server],"order":0,"deal":0,"reason":failure});return {"code":failure}
                    # Journal was committed, but if pause arrived before sending record a definitive local cancellation.
                    if revoked() or self.core.paused() or (permit is not None and permit.is_set()):
                        self.store.event("demo_result",{"code":"BROKER_REJECTED","id":p.id,"account":[a.login,a.server],"order":0,"deal":0,"reason":"LOCAL_PAUSE_BEFORE_SEND"});return {"code":"ENTRIES_PAUSED"}
                    attempted=True; self.uncertain=True
                    try:result=m.order_send(req)
                    except Exception:
                        self.invalidate_entries();raise
                    if result is None:
                        self.invalidate_entries();return {"code":"UNKNOWN_NO_RETRY","id":p.id}
                    outcome=classify(m,result)
                    row={"code":{"ACCEPTED":"DEMO_BROKER_ACCEPTED","REJECTED":"BROKER_REJECTED","UNKNOWN":"DEMO_BROKER_RESULT_RECONCILE"}[outcome],
                         "id":p.id,"account":[a.login,a.server],"account_mode":self.armed_mode,"retcode":result.retcode,"order":int(result.order),"deal":int(result.deal),"risk":risk}
                    self.store.event("demo_result",row)
                    if outcome in ("ACCEPTED","REJECTED"):self.uncertain=False
                    else:self.invalidate_entries()
                    return {**row,"code":{"ACCEPTED":"BROKER_ACCEPTED","REJECTED":"BROKER_REJECTED","UNKNOWN":"BROKER_RESULT_RECONCILE"}[outcome]}

            finally:
                if reserved:self.core.release(p.id)
                m.shutdown()

