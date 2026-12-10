"""Walk-forward comparison without training on the evaluation slice.
Price-unit replay: not currency results, not evidence of profitability.
"""
from dataclasses import replace
from .analytics import replay
def walk_forward(symbol,profile,bars,cost):
    if len(bars)<180:return {"status":"INSUFFICIENT_HISTORY","required":180}
    split=int(len(bars)*.65)
    train=bars[:split]; evaluation=bars[split-50:]
    rows=[]
    for rr in (1.5,1.8,2.2,2.8):
        p=replace(profile,min_rr=rr)
        result=replay(symbol,p,train,cost)
        rows.append((result["net_price_units"]-result["max_drawdown_price_units"],rr,result))
    score,rr,selected=max(rows,key=lambda x:x[0])
    if selected["closed"]<5:return {"status":"INSUFFICIENT_TRAIN_TRADES","train":selected}
    test=replay(symbol,replace(profile,min_rr=rr),evaluation,cost)
    return {"status":"RESEARCH_ONLY","selected_rr":rr,"train":selected,"out_of_sample":test,
            "limitations":"Una sola división temporal; unidades de precio, no USD; sin optimización automática en cuenta."}

def rolling_study(symbol,profile,bars,spread,slip,commission):
    """Independent chronological evaluation folds; no live policy writes."""
    from .research_replay import replay_portfolio
    from statistics import mean
    if len(bars)<700:return {"status":"INSUFFICIENT_HISTORY","received":len(bars),"required":700}
    rows=[];train_size=400;test_size=150
    variants=[replace(profile,min_rr=rr,strategy=kind,pending_only=profile.pending_only or kind=="PENDINGS")
              for rr in (1.5,1.8,2.2,2.8) if rr>=profile.min_rr for kind in ("ADAPTIVE","PENDINGS","RUNNER") if not (kind=="RUNNER" and profile.pending_only)]
    if not variants:variants=[profile]
    for pivot in range(train_size,len(bars)-test_size+1,test_size):
        train=bars[pivot-train_size:pivot]
        # 50 context bars are warmup only, replay starts at index 50.
        test=bars[pivot-50:pivot+test_size]
        ranked=[]
        for cfg in variants:
            r=replay_portfolio(symbol,cfg,train,spread,slip,commission)
            if r.get("closed",0)>=6:
                ranked.append((r["net_r"]-.75*r["max_drawdown_r"],cfg,r))
        if not ranked:
            rows.append({"from":test[50].opened,"to":test[-1].opened,"status":"NO_TRAIN_SAMPLE"});continue
        _,chosen,trained=max(ranked,key=lambda x:x[0])
        tested=replay_portfolio(symbol,chosen,test,spread,slip,commission)
        stressed=replay_portfolio(symbol,chosen,test,spread*1.5,slip*1.5,commission*1.5)
        rows.append({"from":test[50].opened,"to":test[-1].opened,"strategy":chosen.strategy,"rr":chosen.min_rr,"train":trained,"test":tested,"stress":stressed})
    valid=[r for r in rows if "test" in r];closed=sum(r["test"]["closed"] for r in valid)
    return {"status":"RESEARCH_ONLY","symbol":symbol,"frame":profile.frame,"folds":rows,"evaluated_folds":len(valid),"closed":closed,
            "net_r":sum(r["test"]["net_r"] for r in valid),"stress_net_r":sum(r["stress"]["net_r"] for r in valid),
            "positive_folds":sum(r["test"]["net_r"]>0 for r in valid),"enough_sample":len(valid)>=3 and closed>=30,
            "limitations":"Simulación OHLC sin histórico de spread variable, swap ni exactitud intravela. No es evaluación del ranking completo ni aprendizaje automático en dinero real. Parámetros no se aplican automáticamente."}

