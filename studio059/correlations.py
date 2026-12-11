"""Aligned daily intervals, no forward fill and no claim of causation."""
from math import log,sqrt,isfinite
from statistics import mean
from datetime import datetime,timezone,timedelta
import csv,io
from urllib.parse import urlencode
from .broker import daily_closes
from .research_hub import get
def fred_history(series):
    since=(datetime.now(timezone.utc)-timedelta(days=220)).date().isoformat()
    url="https://fred.stlouisfed.org/graph/fredgraph.csv?"+urlencode({"id":series,"cosd":since})
    out={}
    for r in csv.DictReader(io.StringIO(get(url,limit=200000).decode("utf-8-sig"))):
        try:
            v=float(r[series]);date=r.get("observation_date") or r["DATE"]
            if isfinite(v):out[date]=v
        except (KeyError,ValueError,TypeError):continue
    return out
def correlate(a,b,level_b=False):
    days=sorted(set(a)&set(b));rows=[]
    for d,e in zip(days,days[1:]):
        if min(a[d],a[e])<=0 or (not level_b and min(b[d],b[e])<=0):continue
        x=log(a[e]/a[d]);y=b[e]-b[d] if level_b else log(b[e]/b[d])
        if isfinite(x) and isfinite(y):rows.append((e,x,y))
    def calc(rs):
        if len(rs)<20:return {"n":len(rs),"r":None}
        x=[r[1] for r in rs];y=[r[2] for r in rs];mx,my=mean(x),mean(y)
        xx=sum((v-mx)**2 for v in x);yy=sum((v-my)**2 for v in y)
        return {"n":len(rs),"r":sum((u-mx)*(v-my) for u,v in zip(x,y))/sqrt(xx*yy) if xx*yy else None,"from":rs[0][0],"to":rs[-1][0]}
    return {"recent_30":calc(rows[-30:]),"recent_90":calc(rows[-90:])}
def report(expected):
    sources=daily_closes(expected);status={}
    for key,series in (("USD broad","DTWEXBGS"),("US real yield","DFII10"),("SP500","SP500")):
        try:sources[key]=fred_history(series);status[key]="OK" if sources[key] else "EMPTY"
        except Exception as e:status[key]=type(e).__name__
    pairs={}
    for s in ("BTCUSDm","XAUUSDm"):
        for key in sources:
            if key==s or (s=="XAUUSDm" and key=="BTCUSDm"):continue
            if s in sources:pairs[s+" / "+key]=correlate(sources[s],sources[key],key=="US real yield")
    return {"source_status":status,"pairs":pairs,"note":"Fecha UTC de barras MT5 vs fecha observación FRED; retornos sobre intervalos comunes, yields en puntos porcentuales; horarios de cierre no idénticos, no señal causal ni tiempo real."}

