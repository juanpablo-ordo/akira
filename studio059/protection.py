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
from .connectivity import initialize
from .runner_policy import partial_volume,extension
from .structural_protection import pivot_stop
from .currency import conversion
from .profit_lock import net_at,verified_stop
from .broker_result import mutation_outcome

def manage(gateway,snapshot,commission=0):
    if not gateway.armed:return []
    m=gateway._api();out=[]
    with _LOCK:
        if not initialize(m):return [{"code":"MT5_DISCONNECTED"}]
        try:
            a=gateway._check(m,protect=True)
            try:fx=conversion(m,a.currency)
            except Exception:return [{"code":"PROTECTION_FX_UNAVAILABLE","detail":"SL/TP existentes permanecen en el broker"}]
            # Cached candles are only valid for the same authorized account and currency.
            if tuple(snapshot.get("account_id",[]))!=(*gateway.armed,gateway.armed_mode) or snapshot.get("currency")!=a.currency:snapshot={}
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
                if pos.type not in (m.POSITION_TYPE_BUY,m.POSITION_TYPE_SELL):continue
                side=1 if pos.type==m.POSITION_TYPE_BUY else -1
                data=snapshot.get("symbols",{}).get(pos.symbol,{})
                current,rev=gateway.core.profile(pos.symbol)
                frame=rec.get("frame")
                if frame not in FRAMES:continue
                try:
                    profile=replace(Profile(**rec["profile"]),frame=frame) if rec.get("profile") else replace(current,frame=frame)
                    now=time.time()
                    bars=data.get("bars",[]) if data.get("frame")==frame else data.get("histories",{}).get(frame,[])
                    if not bars or len(bars)<50 or now-(bars[-1].opened+FRAMES[frame])>=FRAMES[frame] or bars[-1].opened+FRAMES[frame]>now:
                        raw=m.copy_rates_from_pos(pos.symbol,getattr(m,"TIMEFRAME_"+frame),1,100)
                        if raw is None:continue
                        bars=[Bar(int(r["time"]),float(r["open"]),float(r["high"]),float(r["low"]),float(r["close"]),float(r["tick_volume"])) for r in raw if int(r["time"])+FRAMES[frame]<=now]
                    ind=extra(bars,frame,now)
                    if ind["closed_at"]<=pos.time or sum(b.opened>=pos.time for b in bars)<profile.min_hold_bars:continue
                    tick=m.symbol_info_tick(pos.symbol);info=m.symbol_info(pos.symbol)
                    if not tick or not info or now-tick.time>10 or tick.time>now+2:continue
                    price=tick.bid if side==1 else tick.ask
                    if not 0<tick.bid<=tick.ask:continue
                    if side*(pos.price_open-req["sl"])<=0 or side*(pos.tp-pos.price_open)<=0:
                        out.append({"code":"PROTECTION_GEOMETRY_CHANGED","ticket":pos.ticket});continue
                    p=Proposal(pos.symbol,rev,side,float(pos.price_open),float(req["sl"]),float(pos.tp),now+60)
                    # Require the closed bar as well as executable price to confirm activation.
                    gain_r=side*(bars[-1].c-p.entry)/abs(p.entry-p.stop)
                    unit=float(info.trade_tick_size)
                    if not math.isfinite(unit) or unit<=0:continue
                    profit=m.order_calc_profit(m.ORDER_TYPE_BUY if side==1 else m.ORDER_TYPE_SELL,pos.symbol,pos.volume,p.entry,p.entry+side*unit)
                    if profit is None or profit<=0:continue
                    profit=fx.signed(profit)
                    entry_debits=sum(max(0,-float(d.commission))+max(0,-float(d.fee)) for d in ds if d.entry==m.DEAL_ENTRY_IN)
                    cost=max(0,rec.get("commission_per_lot",commission)*pos.volume)+fx.loss(entry_debits+max(0,-float(pos.swap)))+max(profile.carry_usd_per_lot_day*profile.carry_budget_days,rec.get("carry_budget_usd_per_lot",0))*pos.volume
                    slip=float(rec.get("slip_points",0))*info.point
                    def calc(exit):return m.order_calc_profit(m.ORDER_TYPE_BUY if side==1 else m.ORDER_TYPE_SELL,pos.symbol,pos.volume,p.entry,exit)
                    def net(exit):return net_at(calc,fx,exit,side,slip,cost)
                    original=net(p.stop)
                    if original is None:out.append({"code":"PROTECTION_NET_UNVERIFIED","ticket":pos.ticket});continue
                    goal=max(profile.offset_usd,profile.lock_profit_r*max(0,-original))
                    candidate=protective_stop(p,profile,float(pos.sl),price,ind["atr14"],profit/unit,cost,gain_r>=profile.breakeven_r)
                    if candidate is not None and profile.structural_trail and min(gain_r,side*(price-p.entry)/abs(p.entry-p.stop))>=profile.trail_r:
                        pivot=pivot_stop(bars,side,ind["atr14"],p.entry,pos.time)
                        if pivot is not None and side*(pivot-candidate)>0 and side*(price-pivot)>0:candidate=pivot
                    min_dist=max(info.trade_stops_level,info.trade_freeze_level)*info.point
                    if candidate is not None:
                        proposed=candidate
                        candidate=verified_stop(candidate,pos.sl,price,side,unit,info.digits,min_dist,ind["atr14"],goal,net)
                        if candidate is None:out.append({"code":"PROTECTION_NET_OR_DISTANCE_BLOCK","ticket":pos.ticket,"goal_usd":goal,"estimated_net_usd":net(proposed)})
                    existing_net=net(pos.sl)
                    locked=existing_net is not None and existing_net>=goal and existing_net>0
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
                                        outcome=mutation_outcome(m,result,partial=True)
                                        code="PARTIAL_"+outcome
                                        finish_mutation(gateway.store,(a.login,a.server),ident,outcome!="UNKNOWN",code)
                                        out.append({"code":code,"ticket":pos.ticket,"requested_volume":v,"retcode":getattr(result,"retcode",None)})
                                        if outcome!="UNKNOWN":gateway.uncertain=prior_uncertain
                                        else:gateway.invalidate_entries()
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
                        live=m.positions_get(ticket=pos.ticket);fresh=m.symbol_info_tick(pos.symbol)
                        if live is None or len(live)!=1 or not fresh or not 0<fresh.bid<=fresh.ask or not time.time()-10<=fresh.time<=time.time()+2:continue
                        current_pos=live[0];live_price=fresh.bid if side==1 else fresh.ask
                        if current_pos.volume!=pos.volume or current_pos.sl!=pos.sl or current_pos.tp!=pos.tp or current_pos.type!=pos.type or current_pos.price_open!=pos.price_open or getattr(current_pos,"identifier",current_pos.ticket)!=getattr(pos,"identifier",pos.ticket):continue
                        if candidate!=pos.sl and (side*(candidate-pos.sl)<=0 or side*(live_price-candidate)<=min_dist or net(candidate) is None or net(candidate)<goal):continue
                        if target!=pos.tp and side*(target-live_price)<=min_dist:continue
                        request={"action":m.TRADE_ACTION_SLTP,"symbol":pos.symbol,"position":pos.ticket,"sl":candidate,"tp":target,"magic":MAGIC}
                        check=m.order_check(request)
                        if check is None or check.retcode!=0:continue
                        ident=begin_mutation(gateway.store,(a.login,a.server),pos.ticket,"extend" if target!=pos.tp else "protect",proposal_id=rec["id"],sl=candidate,tp=target,tolerance=unit*.25,position_id=getattr(pos,"identifier",pos.ticket))
                        gateway.uncertain=True
                        result=m.order_send(request)
                        outcome=mutation_outcome(m,result)
                        row={"code":"PROTECTION_"+outcome,"ticket":pos.ticket,"retcode":getattr(result,"retcode",None),"sl":candidate,"tp":target}
                        gateway.store.event("protect_result",row);out.append(row)
                        finish_mutation(gateway.store,(a.login,a.server),ident,outcome!="UNKNOWN",row["code"])
                        if outcome!="UNKNOWN":gateway.uncertain=prior_uncertain
                        else:gateway.invalidate_entries();return out
                except Exception as e:
                    if gateway.uncertain:gateway.invalidate_entries()
                    out.append({"code":"PROTECTION_ERROR","symbol":pos.symbol,"detail":str(e)[:150]})
                    if gateway.uncertain and not prior_uncertain:return out
            return out
        finally:m.shutdown()

