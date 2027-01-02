"""Mapa M5 causal compartido por el gráfico y la selección de órdenes."""
from dataclasses import dataclass
from math import isfinite
from statistics import median


@dataclass(frozen=True)
class Movement:
    high: float
    low: float
    unit: float
    side: int
    stamp: int

    @property
    def retest(self):
        return self.high if self.side > 0 else self.low

    def description(self):
        if self.side:
            direction = 'alcista' if self.side > 0 else 'bajista'
            return f'Ruptura {direction} confirmada en M5. Vigilar retroceso a {self.retest:g}.'
        return f'Escenarios M5 pendientes de cierre: ruptura sobre {self.high:g} o bajo {self.low:g}.'


def movement(bars, now):
    """Use the previous hour as the range. Only evaluate a completed, recent M5."""
    if len(bars) < 14 or not isfinite(now):
        return None
    rows = bars[-14:]
    for index, bar in enumerate(rows):
        if not all(isfinite(v) and v > 0 for v in (bar.open, bar.high, bar.low, bar.close)):
            return None
        if bar.low > min(bar.open, bar.close) or bar.high < max(bar.open, bar.close):
            return None
        if index and bar.time - rows[index - 1].time != 300:
            return None
    last = rows[-1]
    if not 0 <= now - (last.time + 300) < 300:
        return None
    history = rows[1:-1]
    unit = median(max(bar.high - bar.low, abs(bar.high - prev.close), abs(bar.low - prev.close))
                  for prev, bar in zip(rows, history))
    if unit <= 0:
        return None
    upper = max(bar.high for bar in history)
    lower = min(bar.low for bar in history)
    extent = last.high - last.low
    side = 0
    if extent >= 1.4 * unit and abs(last.close - last.open) >= .60 * extent:
        if last.close > upper + .15 * unit and last.close >= last.high - .22 * extent:
            side = 1
        elif last.close < lower - .15 * unit and last.close <= last.low + .22 * extent:
            side = -1
    return Movement(upper, lower, unit, side, last.time)


def movement_pending(frames):
    from strategy import Setup, structural_target
    f = frames.get('M5')
    clock = frames.get('M1')
    if not f or not clock or not clock.bars:
        return []
    signal = movement(f.bars, clock.bars[-1].time + 60)
    if not signal or not signal.side:
        return []
    side, entry = signal.side, signal.retest
    last = f.bars[-1]
    if side * (clock.bars[-1].close - entry) <= 0:
        return []
    stop = min(entry, last.open) - signal.unit if side == 1 else max(entry, last.open) + signal.unit
    target, reason = structural_target(frames, side, entry, stop, f.atr, 'PENDING')
    if min(entry, stop, target) <= 0 or side * (target - entry) < 1.5 * abs(entry - stop):
        return []
    return [Setup(f'IMPULSE:M5:{side}:{signal.stamp}', side, 'PENDING', 'LIMIT',
                  entry, stop, target, clock.atr, 79., signal.stamp,
                  signal.description() + ' ' + reason, 'M5', f.atr)]


def impulse_conflict(frames, now, side):
    frame=frames.get('M5')
    signal=movement(frame.bars,now) if frame else None
    if signal and signal.side and side==-signal.side:
        return signal.description()+' La nueva entrada contraria espera una recuperación confirmada.'
    return ''


def event_message(now, releases=None):
    from scheduled_events import schedule
    near = [(t, label) for t, label in (schedule() if releases is None else releases) if -3600 <= t - now <= 7200]
    if not near:
        return ''
    future = [(t, label) for t, label in near if t > now]
    if future:
        t, label = min(future)
        return f'{label} en {int((t-now)//60)} min · vigilar ambos lados. '
    return 'Ventana posterior a '+max(near)[1]+' · comprobar spread y confirmación al cierre. '


def event_scenarios(bars, now, releases=None):
    """Freeze the reference range at the announcement; exclude the forming candle."""
    from scheduled_events import schedule
    events = [(stamp, label) for stamp, label in (schedule() if releases is None else releases) if -7200 <= stamp-now <= 7200]
    if not events:
        return {}
    # Keep the decision's original levels through the press conference.
    stamp, label = min(events)
    cutoff = min(stamp, now)
    rows = [b for b in bars if b.time+300 <= cutoff][-12:]
    if len(rows) != 12 or cutoff-rows[-1].time-300 >= 300:
        return {}
    if any(b.time-a.time != 300 for a,b in zip(rows,rows[1:])):
        return {}
    if any(not all(isfinite(x) and x > 0 for x in (b.low,b.high)) or b.low>b.high for b in rows):
        return {}
    high, low = max(b.high for b in rows), min(b.low for b in rows)
    if high<=low:
        return {}
    text = (f'{label}: vigilar {high:g} arriba y {low:g} abajo. '
            'LIMIT tras ruptura y retesteo; runner sujeto a confirmación de estructura, spread y riesgo.')
    return {'event_utc':stamp,'range_through':rows[-1].time+300,'high':high,'low':low,
            'phase':'preparación' if now<stamp else 'seguimiento','text':text}


def structural_retest(frames,rules=None):
    """An untested, closed BTC breakout with a real swing still ahead."""
    from strategy import Setup,structural_target,_wick_noise_floor
    m1,m5,m15,h1=(frames.get(tf) for tf in ('M1','M5','M15','H1'))
    if not all((m1,m5,m15,h1)) or not m1.bars or not m5.bars:return []
    now=m1.bars[-1].time+60
    signal=movement(m5.bars,now)
    if not signal or not signal.side:return []
    side=signal.side
    level=signal.retest
    bar=m5.bars[-1]
    if not all(isfinite(n) and n>0 for n in (m1.atr,m5.atr,signal.unit)):return []
    if not (side*m15.trend>=.15 and side*h1.trend>=.18 and 1.2<=m5.volume_ratio<=3.5):return []
    if not (m15.bars and h1.bars and 0<=now-m15.bars[-1].time-900<900
            and 0<=now-h1.bars[-1].time-3600<3600):return []
    # No chasing, reissuing a tested level or inventing a target above a high.
    if not 0<side*(m1.bars[-1].close-level)<=2.5*m5.atr:return []
    tail=[b for b in m1.bars if b.time>=bar.time+300]
    if len(tail)*60!=now-(bar.time+300):return []
    if any(b.time!=bar.time+300+60*i or (b.low<=level if side==1 else b.high>=level)
           for i,b in enumerate(tail)):return []
    stop=(min(bar.low,level) if side==1 else max(bar.high,level))-side*.2*signal.unit
    # Match the planner's existing stop floors before ranking. Keep the
    # original invalidation when it is further away; never squeeze a stop.
    cfg=rules or {}
    floor=max(m1.atr*float(cfg.get('pending_stop_min_m1_atr',1.8)),
              m5.atr*float(cfg.get('pending_stop_min_source_atr',.55)),
              _wick_noise_floor(frames,side)*float(cfg.get('pending_wick_clearance_mult',1.25)))
    stop=level-side*max(floor,side*(level-stop))
    target,why=structural_target(frames,side,level,stop,m5.atr,'PENDING')
    if 'proyección' in why or not all(isfinite(n) and n>0 for n in (level,stop,target)):return []
    extreme=max(b.high for b in [bar,*tail]) if side==1 else min(b.low for b in [bar,*tail])
    if side*(target-extreme)<=0 or side*(target-level)<1.8*abs(level-stop):return []
    return [Setup(f'IMPULSE:M5:{side}:{bar.time}',side,'PENDING','LIMIT',
                  level,stop,target,m1.atr,85.,bar.time,
                  signal.description()+' Volumen M5 y tendencia M15/H1 confirmados. '+why,'M5',m5.atr)]
