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
