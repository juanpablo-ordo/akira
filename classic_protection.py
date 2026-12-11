"""Cost-aware stop calculation in the account currency, using MT5's valuation."""
from math import isfinite
from studio059.profit_lock import verified_stop
from execution import Blocked


def break_even_stop(gateway, position, record, quote, side, candidate, atr):
    info = gateway.api.symbol_info(position.symbol)
    if info is None:
        raise Blocked("Sin ficha de MT5 para verificar el equilibrio.")
    tick = float(info.trade_tick_size or info.point)
    distance = max(info.trade_stops_level, info.trade_freeze_level) * info.point
    settings = gateway.cfg["risk"]
    slip = max(2*tick, quote.spread * settings["slippage_spread_fraction"])
    commission = max(settings["round_turn_commission_per_lot"],
                     float(record.get("entry_fees_per_lot") or 0)) * position.volume
    costs = commission + max(0., -float(getattr(position, "swap", 0) or 0))
    if not all(isfinite(x) and x >= 0 for x in (commission, costs, slip)):
        raise Blocked("Costes de protección no válidos.")
    def net(stop):
        return gateway.profit(position.symbol, side, position.volume,
                              position.price_open, stop-side*slip) - costs
    # Preserve the classic rounding of swing stops whenever that tick covers costs.
    candidate = round(candidate/tick)*tick
    price = verified_stop(candidate, position.sl, quote.bid if side==1 else quote.ask,
                          side, tick, getattr(info,"digits",10), distance, max(atr, tick), 0., net)
    if price is None:
        raise Blocked("El stop actual, los costes o el margen de MT5 impiden mejorar el equilibrio.")
    record["break_even_estimate"] = {"stop":price, "net_at_adverse_exit":net(price),
                                     "assumed_slippage_price":slip, "costs":costs}
    return price
