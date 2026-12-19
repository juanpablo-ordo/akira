"""M15 observations. These checks may defer an entry, never create or resize one."""
from math import ceil, floor, isfinite, log10
from statistics import median


def scenario(symbol, frames, now):
    f = frames.get('M15')
    missing = dict(state='UNKNOWN', detail='Faltan 26 velas M15 cerradas, continuas y recientes.')
    if not symbol.startswith(('BTC', 'XAU')) or not f:
        return missing
    try:
        bars = f.bars[-26:]
        if len(bars) != 26 or not 900 <= now - bars[-1].time < 1800:
            return missing
        if any(b.time - a.time != 900 for a, b in zip(bars, bars[1:])):
            return missing
        if any(not all(isfinite(x) for x in (b.open, b.high, b.low, b.close))
               or not 0 < b.low <= min(b.open,b.close) <= max(b.open,b.close) <= b.high for b in bars):
            return missing
        prior, probe, last = bars[:-2], bars[-2], bars[-1]
        unit = median(max(b.high-b.low,abs(b.high-a.close),abs(b.low-a.close))
                      for a,b in zip(prior,prior[1:]))
        if unit <= 0:
            return missing
    except (TypeError, AttributeError, ValueError):
        return missing
    lo, hi = min(b.low for b in prior), max(b.high for b in prior)
    price = last.close
    travel = sum(abs(b.close-a.close) for a,b in zip(prior,prior[1:]))
    drift = prior[-1].close-prior[0].close
    efficiency = abs(drift)/max(travel,unit)
    squeeze = (max(b.high for b in prior[-8:])-min(b.low for b in prior[-8:])) <= 0.55*(hi-lo)
    squeeze = squeeze and median(b.high-b.low for b in prior[-8:]) < .85*median(b.high-b.low for b in prior[:-8])
    margin = unit*.15
    step = 10**floor(log10(price))
    # Round levels are watch points, never triggers. BTC around 47k -> 45k and 50k.
    step *= .5 if symbol.startswith('BTC') else .1
    up, down = (floor(price/step)+1)*step, (ceil(price/step)-1)*step
    rejected = probe.high > hi+margin and probe.close < hi and last.close < probe.low
    reclaimed = probe.low < lo-margin and probe.close > lo and last.close > probe.high
    direction = 0
    if rejected or reclaimed:
        direction = -1 if rejected else 1
        state = 'REJECTION'
        action = (f'Rechazo de techo confirmado. Invalidación sobre {probe.high:g}.' if rejected else
                  f'Recuperación del piso confirmada. Invalidación bajo {probe.low:g}.')
    elif min(probe.close,price)>hi+margin or max(probe.close,price)<lo-margin:
        direction = 1 if price>hi else -1
        state = 'BREAKOUT'
        action = f'Dos cierres fuera del rango. Vigilar retesteo de {hi if direction>0 else lo:g}.'
    elif price>hi+margin or price<lo-margin or probe.close>hi+margin or probe.close<lo-margin:
        state = 'TEST'
        action = 'Posible ruptura. Esperar aceptación fuera del rango o rechazo confirmado.'
    elif efficiency>=.5 and abs(drift)>=3*unit and not squeeze:
        direction = 1 if drift>0 else -1
        state = 'TREND'
        action = 'Tendencia alcista. Esperar rechazo antes de vender.' if direction>0 else 'Tendencia bajista. Esperar recuperación antes de comprar.'
    elif efficiency<=.28 or squeeze:
        state = 'SQUEEZE' if squeeze else 'RANGE'
        action = ('Compresión' if squeeze else 'Lateralización')+'. Evitar el centro. Vigilar los extremos y exigir confirmación.'
    else:
        state, action = 'MIXED', 'Estructura mixta. Sin confirmación direccional.'
    return dict(state=state, direction=direction, low=lo, high=hi, close=price, closed_at=last.time+900,
                efficiency=round(efficiency,3), round_above=up, round_below=down,
                detail=f'M15 · {lo:g} – {hi:g}. {action} Niveles redondos de referencia: {down:g} y {up:g}.')


def defer_reason(plan, setup, context):
    state = setup['state']
    if state == 'UNKNOWN':
        return ''
    side = plan.side
    center = (plan.entry-setup['low'])/(setup['high']-setup['low'])
    if state in ('SQUEEZE','RANGE') and .3 <= center <= .7:
        return 'Entrada en el centro de una lateralización M15. Esperar un extremo o ruptura confirmada.'
    if state == 'TEST' and (plan.lane=='RUNNER' or 'STOP' in str(plan.kind).upper()):
        return 'Ruptura M15 sin confirmar. Esperar un segundo cierre o rechazo.'
    if setup['direction']*side < 0:
        return 'La estructura M15 contradice la entrada. '+setup['detail']
    if side == setup['direction'] and state in ('TREND','BREAKOUT'):
        chasing = (plan.entry-setup['close'])*side >= 0 or plan.lane=='RUNNER'
        if chasing and (side*context.get('pressure',0) < 0 or
                        (side == 1 and context.get('greed',0)>=80)):
            return 'Esperar retroceso. Movimiento extendido con riesgo externo. '+context['detail']
    return ''
