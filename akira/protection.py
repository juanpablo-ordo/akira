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

def manage(gateway,snapshot,commission=0):
    if not gateway.armed or gateway.uncertain:return []
    m=gateway._api();out=[]
    with _LOCK:
        if not m.initialize(timeout=4000):return [{"code":"MT5_DISCONNECTED"}]
        try:
            a=gateway._check(m)
            positions=m.positions_get()
            if positions is None:return [{"code":"RECONCILE_FAILED"}]
            # Link confirmed broker order/deal with original journal request via comment.
            journal,results,_=audit(gateway.store,(a.login,a.server))
            intents={v["request"].get("comment"):v for v in journal.values()}
            for pos in positions:
                if pos.magic!=MAGIC or pos.comment not in intents:continue
                rec=intents[pos.comment]; req=rec["request"]
                if results.get(rec["id"],{}).get("code")!="DEMO_BROKER_ACCEPTED" or rec.get("account")!=[a.login,a.server]:continue
                if pos.symbol!=req["symbol"] or pos.sl<=0 or pos.tp<=0:continue
                side=1 if pos.type==m.POSITION_TYPE_BUY else -1
                data=snapshot.get("symbols",{}).get(pos.symbol,{})
                current,rev=gateway.core.profile(pos.symbol)
                frame=rec.get("frame")
                if frame not in FRAMES:continue
                try:
                    profile=Profile(**rec["profile"]) if rec.get("profile") else replace(current,frame=frame)
                    now=time.time()
                    bars=data.get("bars",[]) if data.get("frame")==frame else []
                    if not bars:
                        raw=m.copy_rates_from_pos(pos.symbol,getattr(m,"TIMEFRAME_"+frame),1,100)
                        if raw is None:continue
                        bars=[Bar(int(r["time"]),float(r["open"]),float(r["high"]),float(r["low"]),float(r["close"]),float(r["tick_volume"])) for r in raw if int(r["time"])+FRAMES[frame]<=now]
                    ind=extra(bars,frame,now)
                    if ind["closed_at"]<=pos.time or now-pos.time<60:continue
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
                    candidate=protective_stop(p,profile,float(pos.sl),price,ind["atr14"],profit/unit,
                        max(0,rec.get("commission_per_lot",commission)*pos.volume),gain_r>=profile.breakeven_r)
                    if candidate is None:continue
                    candidate=round((math.floor(candidate/unit) if side==1 else math.ceil(candidate/unit))*unit,info.digits)
                    min_dist=max(info.trade_stops_level,info.trade_freeze_level)*info.point
                    if side*(candidate-pos.sl)<=unit*.5 or side*(price-candidate)<=min_dist:continue
                    with gateway.core._lock:
                        if gateway.core.profile(pos.symbol)[1]!=rev:continue
                        gateway._check(m)
                        request={"action":m.TRADE_ACTION_SLTP,"symbol":pos.symbol,"position":pos.ticket,"sl":candidate,"tp":pos.tp,"magic":MAGIC}
                        check=m.order_check(request)
                        if check is None or check.retcode!=0:continue
                        ident=begin_mutation(gateway.store,(a.login,a.server),pos.ticket,"protect",sl=candidate,tp=pos.tp,tolerance=unit*.25,position_id=getattr(pos,"identifier",pos.ticket))
                        gateway.uncertain=True
                        result=m.order_send(request)
                        if result is None:
                            gateway.uncertain=True;return out+[{"code":"PROTECTION_UNKNOWN","ticket":pos.ticket}]
                        row={"code":"PROTECTION_ACCEPTED" if result.retcode==m.TRADE_RETCODE_DONE else "PROTECTION_REJECTED","ticket":pos.ticket,"retcode":result.retcode,"sl":candidate}
                        gateway.store.event("protect_result",row);out.append(row)
                        ok=result.retcode==m.TRADE_RETCODE_DONE
                        finish_mutation(gateway.store,(a.login,a.server),ident,ok,row["code"])
                        if ok:gateway.uncertain=False
                        else:return out
                except Exception as e:out.append({"code":"PROTECTION_ERROR","symbol":pos.symbol,"detail":str(e)[:150]})
            return out
        finally:m.shutdown()
