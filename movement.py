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
