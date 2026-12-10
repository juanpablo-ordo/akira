"""Read closed candles once per broker account, symbol, timeframe and bar revision."""
from .core import FRAMES
from .market import Bar


class ClosedHistory:
    def __init__(self):
        self.account = None
        self.rows = {}

    def select_account(self, identity):
        if self.account != identity:
            self.account = identity
            self.rows.clear()

    @staticmethod
    def bars(records, frame, now):
        if records is None:
            return []
        return [Bar(int(r["time"]), float(r["open"]), float(r["high"]), float(r["low"]),
                    float(r["close"]), float(r["tick_volume"]))
                for r in records if int(r["time"]) + FRAMES[frame] <= now]

    def read(self, api, symbol, frame, now, count=240):
        key = symbol, frame
        tf = getattr(api, "TIMEFRAME_" + frame)
        cached = self.rows.get(key)
        if cached and len(cached) == count:
            last = self.bars(api.copy_rates_from_pos(symbol, tf, 1, 1), frame, now)
            if last and last[-1] == cached[-1]:
                return cached
        rows = self.bars(api.copy_rates_from_pos(symbol, tf, 1, count), frame, now)
        if rows:
            self.rows[key] = rows
        else:
            self.rows.pop(key, None)
        return rows

