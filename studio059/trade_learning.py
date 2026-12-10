"""Attribute fully closed positions to confirmed AKIRA orders; never infer ownership.
Research statistics only. Account, entry strategy, costs and risk remain explicit."""
from datetime import datetime,timezone,timedelta
from math import isfinite,sqrt
from statistics import mean,stdev
from .broker import _LOCK
from .account_policy import mode
from .order_journal import audit
from .adaptive import train as fit_predictor
from .connectivity import initialize

def metrics(rows):
    if any(type(x.get("net_r")) not in (int,float) or not isfinite(x["net_r"]) or type(x.get("net")) not in (int,float) or not isfinite(x["net"]) for x in rows):raise ValueError("Resultados históricos inválidos")
    r=[x["net_r"] for x in rows];n=len(r)
    if not n:return {"n":0,"status":"NO_SAMPLE"}
    mu=mean(r);sd=stdev(r) if n>1 else None
    # Descriptive normal approximation, not independent-trade proof.
    se=sd/sqrt(n) if sd is not None else None
    win=sum(x>0 for x in r);gain=sum(max(0,x) for x in r);loss=sum(max(0,-x) for x in r)
    equity=peak=dd=0.
    for x in r:
        equity+=x;peak=max(peak,equity);dd=max(dd,peak-equity)
    return {"n":n,"net_usd":sum(x["net"] for x in rows),"net_r":sum(r),"expectancy_r":mu,"win_rate":win/n,
            "profit_factor":gain/loss if loss else None,"drawdown_r":dd,
            "mean_interval_approx":[mu-1.96*se,mu+1.96*se] if se is not None else None}
def attribute(intents,results,deals,live_ids,entry_in,entry_out,trade_types,magic):
    by_pos={}
    for d in deals:
        if d.type in trade_types and d.position_id:
            by_pos.setdefault(d.position_id,[]).append(d)
    rows=[];excluded={}
    for ident,result in results.items():
        if result.get("code")!="DEMO_BROKER_ACCEPTED":continue
        rec=intents[ident];req=rec["request"];order=result.get("order")
        candidates={d.position_id for ds in by_pos.values() for d in ds if d.entry==entry_in and d.magic==magic and d.symbol==rec["symbol"] and ((order and d.order==order) or (result.get("deal") and d.ticket==result["deal"]))}
        if len(candidates)!=1:excluded[ident]="ENTRY_NOT_UNIQUE";continue
        pos=next(iter(candidates));ds=sorted(by_pos[pos],key=lambda d:(d.time,d.ticket))
        if any(not all(type(getattr(d,k)) in (int,float) and isfinite(getattr(d,k)) for k in ("volume","price","time")) or d.volume<=0 or d.price<=0 for d in ds):
            excluded[ident]="INVALID_DEAL";continue
        if pos in live_ids:excluded[ident]="OPEN";continue
        ins=[d for d in ds if d.entry==entry_in];outs=[d for d in ds if d.entry in entry_out]
        if len(ins)+len(outs)!=len(ds) or any(d.order!=order for d in ins) or not ins or not outs or any(d.symbol!=rec["symbol"] for d in ds):
            excluded[ident]="MIXED_OR_REVERSED";continue
        if abs(sum(d.volume for d in ins)-sum(d.volume for d in outs))>1e-7:
            excluded[ident]="INCOMPLETE_VOLUME";continue
        risk=result.get("risk",{}).get("risk")
        if type(risk) not in (float,int) or not isfinite(risk) or risk<=0:
            excluded[ident]="ORIGINAL_RISK_UNKNOWN";continue
        fields={k:sum(float(getattr(d,k)) for d in ds) for k in ("profit","commission","swap","fee")}
        net=sum(fields.values())
        if not all(isfinite(x) for x in fields.values()):excluded[ident]="INVALID_COST";continue
        rows.append({"id":ident,"position_id":int(pos),"symbol":rec["symbol"],"frame":rec.get("frame"),"kind":rec.get("kind","UNKNOWN"),
                     "strategy":rec.get("profile",{}).get("strategy"),"closed_at":outs[-1].time,"opened_at":ins[0].time,"features":rec.get("features"),"net":net,"risk":risk,"net_r":net/risk,
                     "entry_price":sum(d.price*d.volume for d in ins)/sum(d.volume for d in ins),
                     "planned_entry":req["price"],**fields})
    # Refuse ambiguous attribution to more than one proposal.
    counts={}
    for r in rows:counts[r["position_id"]]=counts.get(r["position_id"],0)+1
    return sorted([r for r in rows if counts[r["position_id"]]==1],key=lambda x:x["closed_at"]),excluded
def learn(store,expected,days=90):
    import MetaTrader5 as m
    if days not in (30,90,180):raise ValueError("Periodo inválido")
    with _LOCK:
        if not initialize(m):raise RuntimeError("MT5 desconectado")
        try:
            a=m.account_info()
            if not a or (a.login,a.server,mode(m,a))!=tuple(expected):raise RuntimeError("Cuenta cambió")
            if a.currency!="USD":raise ValueError("Aprendizaje monetario requiere USD")
            end=datetime.now(timezone.utc);start=end-timedelta(days=days)
            intents,results,_=audit(store,(a.login,a.server))
            intents={k:v for k,v in intents.items() if v.get("account_mode")==expected[2] and v["stamp"]>=start.timestamp()}
            results={k:v for k,v in results.items() if k in intents}
            ds=m.history_deals_get(start,end);positions=m.positions_get()
            if ds is None or positions is None:raise RuntimeError("Historial MT5 incompleto")
            live_ids={getattr(p,"identifier",p.ticket) for p in positions}
            current=m.account_info()
            if not current or (current.login,current.server,mode(m,current),current.currency)!=(a.login,a.server,mode(m,a),a.currency):raise RuntimeError("Cuenta cambió durante el aprendizaje")
        finally:m.shutdown()
    rows,excluded=attribute(intents,results,ds,live_ids,m.DEAL_ENTRY_IN,(m.DEAL_ENTRY_OUT,m.DEAL_ENTRY_OUT_BY),(m.DEAL_TYPE_BUY,m.DEAL_TYPE_SELL),502026)
    groups={}
    for r in rows:groups.setdefault((r["symbol"],r["frame"],r["kind"],r["strategy"]),[]).append(r)
    evaluation=[]
    for key,items in groups.items():
        cut=int(len(items)*.7);train=metrics(items[:cut]);holdout=metrics(items[cut:])
        enough=train["n"]>=30 and holdout["n"]>=15
        evaluation.append({"group":key,"train":train,"holdout":holdout,"sample_sufficient":enough,
            "consistent_negative":bool(enough and train["mean_interval_approx"][1]<0 and holdout["mean_interval_approx"][1]<0)})
    cohorts={}
    for r in rows:
        if r["frame"]:cohorts.setdefault(r["symbol"]+"|"+r["frame"],[]).append(r)
    predictors={key:fit_predictor(items) for key,items in cohorts.items()}
    return {"predictors":predictors,"source":"MT5 + journal","account_mode":expected[2],"days":days,"summary":metrics(rows),"groups":evaluation,
            "rows":rows,"excluded":excluded,"note":"Solo posiciones cerradas atribuibles, costos registrados en deals; cargos separados no asignados. Intervalos descriptivos, dependencia temporal no corregida. Sin cambios automáticos de riesgo."}


def experience_for(report,symbol,frame,kind,strategy):
    if not report:return {"status":"NO_HISTORY"}
    for g in report.get("groups",[]):
        if tuple(g["group"])!=(symbol,frame,kind,strategy):continue
        def short(row):
            return {k:row.get(k) for k in ("n","expectancy_r","net_r","mean_interval_approx")}
        return {"status":"OBSERVED" if g["sample_sufficient"] else "INSUFFICIENT_SAMPLE","train":short(g["train"]),"holdout":short(g["holdout"]),"consistent_negative":g["consistent_negative"],"note":"Historical descriptive evidence, not a probability or guarantee"}
    return {"status":"NO_MATCHING_HISTORY"}

