"""Market evidence for charts, separate from the MT5 trading worker."""
from bisect import bisect_right
from collections import deque
import json
import math
import threading
import time

from strategy import Bar, frame


def indicator_history(timeframe, rows, limit=48):
    bars = [Bar(**row) for row in rows]
    points = {}
    for end in range(max(60, len(bars) - limit + 1), len(bars) + 1):
        try:
            snapshot = frame(timeframe, bars[:end])
        except ValueError:
            continue
        values = {**snapshot.extra, 'rsi': snapshot.rsi, 'macd': snapshot.macd_hist,
                  'ema9': snapshot.fast, 'ema21': snapshot.slow, 'trend': snapshot.trend,
                  'atr': snapshot.atr, 'volume_ratio': snapshot.volume_ratio,
                  'band_low': snapshot.band_low, 'band_high': snapshot.band_high}
        points[bars[end - 1].time] = {
            key: value for key, value in values.items()
            if type(value) in (int, float) and math.isfinite(value)}
    return points


def liquidation_events(message, now):
    if not isinstance(message, dict) or message.get('topic') != 'allLiquidation.BTCUSDT':
        return []
    events = []
    for row in (message.get('data') or ())[:4096]:
        try:
            if row['s'] != 'BTCUSDT' or row['S'] not in ('Buy', 'Sell'):
                continue
            stamp, price, size = int(row['T']) / 1000, float(row['p']), float(row['v'])
            if now - 86400 <= stamp <= now + 3 and all(math.isfinite(x) and x > 0 for x in (price, size)):
                events.append((stamp, price, size, row['S']))
        except (TypeError, ValueError, KeyError, OverflowError):
            continue
    return events


def chart_marks(events, bars, period):
    times = [row['time'] for row in bars]
    marks = {}
    for stamp, price, size, side in events:
        index = bisect_right(times, stamp) - 1
        if index < 0 or stamp >= times[index] + period:
            continue
        # One quantity-weighted reference per candle and side, bounded even during cascades.
        value, quantity = marks.get((index, side), (0., 0.))
        marks[index, side] = (value + size * price, quantity + size)
    return tuple((index, value / quantity, quantity, side)
                 for (index, side), (value, quantity) in sorted(marks.items()))


class LiquidationFeed:
    def __init__(self):
        self.lock = threading.Lock()
        self.events = deque(maxlen=4096)
        self.state = 'Sin conexión'
        self.stop = threading.Event()
        self.thread = None

    def start(self):
        if self.thread is None and not self.stop.is_set():
            self.thread = threading.Thread(target=self._run, name='BybitLiquidations', daemon=True)
            self.thread.start()

    def snapshot(self):
        with self.lock:
            now = time.time()
            return self.state, tuple(event for event in self.events if event[0] >= now - 86400)

    def _state(self, state):
        with self.lock:
            self.state = state

    def _run(self):
        from network_tls import https_context
        delay = 2
        while not self.stop.is_set():
            try:
                from websockets.sync.client import connect
                self._state('Conectando')
                with connect('wss://stream.bybit.com/v5/public/linear', ssl=https_context(),
                             open_timeout=6, close_timeout=2, max_size=512 * 1024) as ws:
                    ws.send(json.dumps({'op':'subscribe','args':['allLiquidation.BTCUSDT']}))
                    ping = time.monotonic()
                    while not self.stop.is_set():
                        if time.monotonic() - ping >= 18:
                            ws.send('{"op":"ping"}')
                            ping = time.monotonic()
                        try:
                            message = json.loads(ws.recv(timeout=2))
                        except TimeoutError:
                            continue
                        if message.get('op') == 'subscribe':
                            if message.get('success') is not True:
                                raise ValueError('Suscripción rechazada')
                            self._state('Conectado')
                            delay = 2
                        events = liquidation_events(message, time.time())
                        with self.lock:
                            self.events.extend(events)
            except Exception:
                self._state('Sin conexión · reintentando')
                self.stop.wait(delay)
                delay = min(90, delay * 2)
