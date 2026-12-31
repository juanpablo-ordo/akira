"""Instrument-scoped checks using closed bars and dated external evidence."""
from math import isfinite
from statistics import median
from movement import movement

def evidence(symbol, context, now):
    asset=symbol[:3]
    rows=context.get('events') or []
    events=[r for r in rows if symbol in r.get('symbols',[]) and
            isinstance(r.get('published_utc'),(int,float)) and 0<=now-r['published_utc']<1800]
    names=(context.get('crowd') or {}).get(asset,[])
    mood=(context.get('daily_context') or {}).get(symbol,{})
    result={}
    if context.get('broadcasts'):
        from public_media import confirmations
        from strategy_adaptation import RULES
        from live_markets import crowd
        samples=context['broadcasts']
        names=crowd(samples,now).get(asset,[])
        for (instrument,topic),matches in confirmations(samples,now).items():
            if instrument==asset and topic in RULES:
                result['mentions_'+topic]=len({m['name'] for m in matches})
    if events:result['recent_events']=len(events)
    if names:result['crowding_mentions']=len(set(names))
    if asset=='BTC' and isinstance(mood.get('greed'),(int,float)) and 0<=mood['greed']<=100:
        result['btc_daily_sentiment']=mood['greed']
    if mood.get('pressure') in (-1,1):result['equity_pressure']=mood['pressure']
    return result

def tactical(symbol,frames,setup,ctx,now):
    facts=evidence(symbol,ctx,now)
    side=0
    burst=False
    bars=getattr(frames.get('M5'),'bars',())
    try:
        move=movement(bars,now)
        if move and move.side:
            side=move.side
            volumes=[bar.volume for bar in bars[-13:]]
            if all(isfinite(v) and v>0 for v in volumes):
                typical=median(volumes[:-1])
                burst=volumes[-1]>=1.8*typical and abs(bars[-1].close-bars[-1].open)>=1.5*move.unit
    except (AttributeError,TypeError,ValueError,OverflowError):
        pass
    state=setup['state']
    risk=[]
    if burst:risk.append('impulso M5 con volumen elevado')
    if facts.get('recent_events'):risk.append('noticia fechada en los últimos 30 min')
    if facts.get('crowding_mentions'):risk.append('menciones de euforia o pánico en muestras de directos')
    if facts.get('btc_daily_sentiment',50)>=80:risk.append('codicia diaria elevada')
    if facts.get('btc_daily_sentiment',50)<=20:risk.append('miedo diario elevado')
    # A headline or influencer alone cannot trigger or suppress a position.
    stretched=burst and bool(facts.get('recent_events') or facts.get('crowding_mentions',0)>=2
                    or (side==1 and facts.get('btc_daily_sentiment',0)>=80)
                    or (side==-1 and facts.get('btc_daily_sentiment',100)<=20))
    if stretched:
        idea='Esperar retesteo M5. Evitar perseguir la vela con STOP o runner.'
    elif state in ('RANGE','SQUEEZE'):
        idea='Vigilar ambos extremos. LIMIT solo tras rechazo. Riesgo de ruptura falsa.'
    elif state=='TEST':
        idea='Esperar el segundo cierre M15. Una mecha puede invalidar la ruptura.'
    elif state in ('BREAKOUT','TREND','REJECTION'):
        idea=('Buscar retroceso '+('alcista' if setup.get('direction')==1 else 'bajista')+
              ' y confirmación M5. Evaluar runner si sigue la estructura. Riesgo de giro rápido.')
    else:idea='Sin patrón M15 concluyente. Esperar datos recientes.'
    return dict(facts=facts,impulse=side,extended=stretched,idea=idea,
                detail=idea+(' Atención a '+', '.join(risk)+'.' if risk else ''))

def caution(plan,tactic):
    if (tactic.get('extended') and plan.side==tactic.get('impulse') and
            (plan.lane=='RUNNER' or str(plan.kind).upper()=='STOP')):
        return tactic['detail']
    return ''

def contrast(symbol,info,context,now):
    """Read-only technical checks for each idea, separate from permission to trade."""
    from public_media import confirmations
    from strategy_adaptation import RULES,condition
    groups=confirmations(context.get('broadcasts') or [],now)
    plans=[p for p in info.get('scenario_book',[]) if p.get('side') in (1,-1) and p.get('entry')]
    runner=(info.get('runner') or {}).get('plan')
    if runner:plans.append(dict(runner,lane='RUNNER'))
    checks=[]
    for (asset,key),rows in groups.items():
        if symbol[:3]!=asset or key not in RULES:continue
        for p in plans[:10]:
            ok=condition(key,p,info.get('frames') or {})
            if ok is None:continue
            checks.append(dict(name=RULES[key]['name'],rule=key,channels=sorted({r['name'] for r in rows}),
                side=p['side'],kind='RUNNER' if p.get('lane')=='RUNNER' else p.get('kind'),
                entry=p['entry'],passed=ok,expires=min(r['observed'] for r in rows)+600))
    return checks
