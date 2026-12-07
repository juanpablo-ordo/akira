"""Manage only orders explicitly tagged by this demo build, with recorded provenance.
Never creates exposure or closes a third-party position.
"""
import time,math
from dataclasses import replace
from .core import Proposal,protective_stop,Profile,FRAMES
from .market import Bar
from .order_journal import audit,begin_mutation,finish_mutation
from .analytics import extra
from .demo import MAGIC
from .broker import _LOCK
from .runner_policy import partial_volume,extension
from .structural_protection import pivot_stop
from .currency import conversion

def manage(gateway,snapshot,commission=0):
    if not gateway.armed:return []
    m=gateway._api();out=[]
    with _LOCK:
        if not m.initialize(timeout=4000):return [{"code":"MT5_DISCONNECTED"}]
        try:
            a=gateway._check(m,protect=True)
            try:fx=conversion(m,a.currency)
            except Exception:return [{"code":"PROTECTION_FX_UNAVAILABLE","detail":"SL/TP existentes permanecen en el broker"}]
            positions=m.positions_get()
            if positions is None:return [{"code":"RECONCILE_FAILED"}]
            # Link confirmed broker order/deal with original journal request via comment.
            journal,results,mutations=audit(gateway.store,(a.login,a.server))
            blocked={x['ticket'] for x in mutations.values()}
            unknown_symbols={x['symbol'] for k,x in journal.items() if k not in results}
            prior_uncertain=gateway.uncertain
            intents={v["request"].get("comment"):v for v in journal.values()}
            attempted={(r["payload"].get("proposal_id"),r["payload"].get("operation")) for r in gateway.store.events_of(("mutation_intent",)) if r["payload"].get("account")==[a.login,a.server]}
            for pos in positions:
                if pos.magic!=MAGIC or pos.comment not in intents or pos.ticket in blocked or pos.symbol in unknown_symbols:continue
                rec=intents[pos.comment]; req=rec["request"]
                if results.get(rec["id"],{}).get("code")!="DEMO_BROKER_ACCEPTED" or rec.get("account")!=[a.login,a.server]:continue
                if pos.symbol!=req["symbol"] or pos.sl<=0 or pos.tp<=0:continue
                # For netting and hedging, never modify a position with foreign additions or reversals.
                ds=m.history_deals_get(position=getattr(pos,"identifier",pos.ticket));order=results[rec["id"]].get("order")
                if not ds or not order or any(d.entry not in (m.DEAL_ENTRY_IN,m.DEAL_ENTRY_OUT,m.DEAL_ENTRY_OUT_BY) for d in ds) or any(d.order!=order for d in ds if d.entry==m.DEAL_ENTRY_IN) or abs(sum(d.volume if d.entry==m.DEAL_ENTRY_IN else -d.volume for d in ds)-pos.volume)>1e-7:
                    out.append({"code":"PROTECTION_OWNERSHIP_UNVERIFIED","symbol":pos.symbol,"ticket":pos.ticket});continue
                side=1 if pos.type==m.POSITION_TYPE_BUY else -1
                data=snapshot.get("symbols",{}).get(pos.symbol,{})
                current,rev=gateway.core.profile(pos.symbol)
                frame=rec.get("frame")
                if frame not in FRAMES:continue
                try:
                    profile=replace(Profile(**rec["profile"]),frame=frame) if rec.get("profile") else replace(current,frame=frame)
                    now=time.time()
                    bars=data.get("bars",[]) if data.get("frame")==frame else []
                    if not bars:
                        raw=m.copy_rates_from_pos(pos.symbol,getattr(m,"TIMEFRAME_"+frame),1,100)
                        if raw is None:continue
                        bars=[Bar(int(r["time"]),float(r["open"]),float(r["high"]),float(r["low"]),float(r["close"]),float(r["tick_volume"])) for r in raw if int(r["time"])+FRAMES[frame]<=now]
                    ind=extra(bars,frame,now)
                    if ind["closed_at"]<=pos.time or sum(b.opened>=pos.time for b in bars)<profile.min_hold_bars:continue
                    tick=m.symbol_info_tick(pos.symbol);info=m.symbol_info(pos.symbol)
                    if not tick or not info or now-tick.time>10 or tick.time>now+2:continue
                    price=tick.bid if side==1 else tick.ask
                    p=Proposal(pos.symbol,rev,side,float(pos.price_open),float(req["sl"]),float(pos.tp),now+60)
                    # Require the closed bar as well as executable price to confirm activation.
                    gain_r=side*(bars[-1].c-p.entry)/abs(p.entry-p.stop)
                    unit=float(info.trade_tick_size)
                    if unit<=0:continue
                    profit=m.order_calc_profit(m.ORDER_TYPE_BUY if side==1 else m.ORDER_TYPE_SELL,pos.symbol,pos.volume,p.entry,p.entry+side*unit)
                    if profit is None or profit<=0:continue
                    profit=fx.signed(profit)
                    cost=max(0,rec.get("commission_per_lot",commission)*pos.volume)+fx.loss(max(0,-float(pos.swap)))+max(profile.carry_usd_per_lot_day*profile.carry_budget_days,rec.get("carry_budget_usd_per_lot",0))*pos.volume
                    candidate=protective_stop(p,profile,float(pos.sl),price,ind["atr14"],profit/unit,cost,gain_r>=profile.breakeven_r)
                    if candidate is not None and profile.structural_trail and min(gain_r,side*(price-p.entry)/abs(p.entry-p.stop))>=profile.trail_r:
                        pivot=pivot_stop(bars,side,ind["atr14"],p.entry,pos.time)
                        if pivot is not None and side*(pivot-candidate)>0 and side*(price-pivot)>0:candidate=pivot
                    min_dist=max(info.trade_stops_level,info.trade_freeze_level)*info.point
                    if candidate is not None:
                        candidate=round((math.floor(candidate/unit) if side==1 else math.ceil(candidate/unit))*unit,info.digits)
                        if side*(candidate-pos.sl)<=unit*.5 or side*(price-candidate)<=min_dist:candidate=None
                    locked=side*(pos.sl-p.entry)*profit/unit>cost
                    eligible=not prior_uncertain and (rec.get("kind")=="RUNNER" or profile.pending_runner and rec.get("kind") in ("LIMIT","STOP")) and locked
                    if candidate is None and eligible and profile.partial_pct>0 and (rec["id"],"partial") not in attempted and min(gain_r,side*(price-p.entry)/abs(p.entry-p.stop))>=profile.partial_at_r:
                        v=partial_volume(pos.volume,info.volume_min,info.volume_step,profile.partial_pct)
                        # Do not touch mixed, manually increased or reversed positions.
                        ds=m.history_deals_get(position=getattr(pos,"identifier",pos.ticket))
                        order=results[rec["id"]].get("order")
                        if v and ds and order and all(d.entry in (m.DEAL_ENTRY_IN,m.DEAL_ENTRY_OUT,m.DEAL_ENTRY_OUT_BY) for d in ds) and all(d.order==order for d in ds if d.entry==m.DEAL_ENTRY_IN) and abs(sum(d.volume if d.entry==m.DEAL_ENTRY_IN else -d.volume for d in ds)-pos.volume)<1e-7:
                            mask=int(info.filling_mode)
                            filling=m.ORDER_FILLING_FOK if mask&1 else m.ORDER_FILLING_IOC if mask&2 else None
                            if filling is not None:
                                with gateway.core._lock:
                                    if gateway.core.profile(pos.symbol)[1]!=rev:continue
                                    gateway._check(m)
                                    comment="AP"+rec["id"][:20]
                                    close_req={"action":m.TRADE_ACTION_DEAL,"position":pos.ticket,"symbol":pos.symbol,"volume":v,"type":m.ORDER_TYPE_SELL if side==1 else m.ORDER_TYPE_BUY,"price":price,"deviation":int(rec.get("slip_points",0)),"magic":MAGIC,"comment":comment,"type_filling":filling,"type_time":m.ORDER_TIME_GTC}
                                    check=m.order_check(close_req)
                                    if check is not None and check.retcode==0:
                                        ident=begin_mutation(gateway.store,(a.login,a.server),pos.ticket,"partial",proposal_id=rec["id"],position_id=getattr(pos,"identifier",pos.ticket),comment=comment,volume=v)
                                        gateway.uncertain=True
                                        result=m.order_send(close_req)
                                        if result is None:return out+[{"code":"PARTIAL_UNKNOWN","ticket":pos.ticket}]
                                        ok=result.retcode in (m.TRADE_RETCODE_DONE,m.TRADE_RETCODE_DONE_PARTIAL) and bool(result.deal)
                                        finish_mutation(gateway.store,(a.login,a.server),ident,ok,"PARTIAL_ACCEPTED" if ok else "PARTIAL_UNKNOWN")
                                        out.append({"code":"PARTIAL_ACCEPTED" if ok else "PARTIAL_UNKNOWN","ticket":pos.ticket,"requested_volume":v,"retcode":result.retcode})
                                        if ok:gateway.uncertain=False
                                        return out
                    target=None
                    if eligible and profile.extend_atr>0 and (rec["id"],"extend") not in attempted:
                        target=extension(side,p.entry,pos.sl,float(req["tp"]),pos.tp,price,ind["atr14"],bars[-1].c,ind["ema21"],ind["ema50"],ind["adx14_simple"],profile.extend_atr)
                        if target is not None:
                            target=round((math.floor(target/unit) if side==1 else math.ceil(target/unit))*unit,info.digits)
                            if side*(target-pos.tp)<=unit*.5 or side*(target-price)<=min_dist:target=None
                    if candidate is None and target is None:continue
                    candidate=pos.sl if candidate is None else candidate
                    target=pos.tp if target is None else target
                    with gateway.core._lock:
                        if gateway.core.profile(pos.symbol)[1]!=rev:continue
                        gateway._check(m,protect=True)
                        request={"action":m.TRADE_ACTION_SLTP,"symbol":pos.symbol,"position":pos.ticket,"sl":candidate,"tp":target,"magic":MAGIC}
                        check=m.order_check(request)
                        if check is None or check.retcode!=0:continue
                        ident=begin_mutation(gateway.store,(a.login,a.server),pos.ticket,"extend" if target!=pos.tp else "protect",proposal_id=rec["id"],sl=candidate,tp=target,tolerance=unit*.25,position_id=getattr(pos,"identifier",pos.ticket))
                        gateway.uncertain=True
                        result=m.order_send(request)
                        if result is None:
                            gateway.uncertain=True;return out+[{"code":"PROTECTION_UNKNOWN","ticket":pos.ticket}]
                        row={"code":"PROTECTION_ACCEPTED" if result.retcode==m.TRADE_RETCODE_DONE else "PROTECTION_REJECTED","ticket":pos.ticket,"retcode":result.retcode,"sl":candidate,"tp":target}
                        gateway.store.event("protect_result",row);out.append(row)
                        ok=result.retcode==m.TRADE_RETCODE_DONE
                        finish_mutation(gateway.store,(a.login,a.server),ident,ok,row["code"])
                        if ok:gateway.uncertain=prior_uncertain
                        else:return out
                except Exception as e:out.append({"code":"PROTECTION_ERROR","symbol":pos.symbol,"detail":str(e)[:150]})
            return out
        finally:m.shutdown()
