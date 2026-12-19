"""Indicative daily public data. Never a substitute for a broker quote."""
from datetime import datetime, timezone
from math import isfinite
from statistics import correlation, StatisticsError
from urllib.parse import quote

EQUITIES = ('QQQ', 'COIN', 'MSTR', 'NVDA')
TARGETS = {'BTC':'BTC-USD','XAU':'GC=F'}
INDEX = 'https://api.alternative.me/fng/?limit=1&format=json'


def day(stamp):
    return datetime.fromtimestamp(stamp,timezone.utc).date()


def sentiment(fetch,now):
    row = fetch(INDEX)['data'][0]
    value, stamp = int(row['value']), int(row['timestamp'])
    if not 0 <= value <= 100 or not 0 <= now-stamp <= 36*3600:
        raise ValueError('Índice de sentimiento ausente o vencido')
    return dict(value=value, observed=stamp, url=INDEX,
                detail=f'Alternative.me · Miedo y codicia BTC {value}/100 · {day(stamp)} UTC')


def history(ticker,fetch,now):
    url='https://query1.finance.yahoo.com/v8/finance/chart/'+quote(ticker,safe='')+'?interval=1d&range=3mo'
    row=fetch(url)['chart']['result'][0]
    if row['meta']['symbol'] != ticker:
        raise ValueError('Instrumento de referencia incorrecto')
    points={}
    for ts,price in zip(row['timestamp'],row['indicators']['quote'][0]['close'],strict=True):
        if price is None or day(ts)>=day(now) or not isfinite(price) or price<=0:
            continue
        points[day(ts).isoformat()]=price
    if len(points)<22 or (day(now)-datetime.fromisoformat(max(points)).date()).days>4:
        raise ValueError('Historial insuficiente o antiguo de '+ticker)
    return dict(points=points,url=url,detail=f'Yahoo Finance · {ticker} · hasta {max(points)} UTC')


def schedule(cfg,clock,fetch):
    active={token for token in TARGETS if any(on and s.startswith(token) for s,on in cfg['symbols'].items())}
    if not active or not cfg['research'].get('global_markets',True):
        return {}
    jobs={'daily:'+t:(3600,lambda t=t:history(t,fetch,clock())) for t in
          (*EQUITIES,*(TARGETS[k] for k in sorted(active)))}
    if 'BTC' in active:
        jobs['daily:sentiment']=(1800,lambda:sentiment(fetch,clock()))
    return jobs


def context(symbol,sources,now):
    def data(name):
        row=sources.get('daily:'+name) or {}
        if not row.get('updated') or row.get('error') or not 0<=now-float(row['updated'])<7200:
            return {}
        return row.get('data') or {}
    target=TARGETS.get(symbol[:3])
    result={'pressure':0,'pairs':[]}
    if not target:
        return result
    notes=[]
    if symbol.startswith('BTC'):
        mood=data('sentiment')
        if mood and 0<=now-mood.get('observed',0)<=36*3600 and 0<=mood.get('value',-1)<=100:
            result['greed']=mood['value']
            notes.append(f"Alternative.me · BTC {mood['value']}/100 ({day(mood['observed'])} UTC), indicador indirecto del ánimo.")
    base=data(target).get('points',{})
    for ticker in EQUITIES:
        try:
            series=data(ticker).get('points',{})
            days=sorted(set(base)&set(series))[-32:]
            age=(day(now)-datetime.fromisoformat(days[-1]).date()).days
            if len(days)<22 or not 1<=age<=4:
                continue
            def returns(points):
                return [points[y]/points[x]-1 for x,y in zip(days,days[1:])]
            a,b=returns(base),returns(series)
            # Estimate on earlier pairs only. Use the last session separately.
            r=correlation(a[:-1],b[:-1])
            if not isfinite(r) or not isfinite(b[-1]):
                continue
            result['pairs'].append(dict(ticker=ticker,date=days[-1],n=len(a)-1,r=round(r,3),
                                        change=round(100*b[-1],2),age=age))
        except (StatisticsError,IndexError,ValueError,TypeError,ZeroDivisionError,OverflowError):
            continue
    pairs=result['pairs']
    if pairs:
        notes.append('Yahoo Finance · '+target+' vs. cierres diarios (asociación, no causalidad): '+
                     ', '.join(f"{p['ticker']} {p['change']:+.2f}% r={p['r']:.2f} n={p['n']} al {p['date']}" for p in pairs))
        # Use only the latest completed day and require ETF + at least one equity.
        votes={p['ticker']:p['r']*p['change'] for p in pairs
               if p['age']==1 and abs(p['r'])>=.5 and abs(p['change'])>=2}
        for side in (-1,1):
            if side*votes.get('QQQ',0)>0 and sum(side*v>0 for v in votes.values())>=2:
                result['pressure']=side
    result['detail']=' '.join(notes) or 'Sin contexto diario utilizable.'
    return result
