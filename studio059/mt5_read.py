"""Optional MT5 read-only inspection; no order_send exists in this preview."""
from .connectivity import initialize
def inspect():
    try:
        import MetaTrader5 as mt5
    except ImportError:
        return {"status":"UNAVAILABLE","detail":"MetaTrader5 no está incluido en esta vista de ingeniería"}
    if not initialize(mt5):
        return {"status":"DISCONNECTED","detail":str(mt5.last_error())}
    try:
        account=mt5.account_info()
        if account is None:
            return {"status":"DISCONNECTED","detail":"No hay cuenta disponible"}
        symbols={}
        for s in ("BTCUSDm","XAUUSDm"):
            tick=mt5.symbol_info_tick(s); info=mt5.symbol_info(s)
            symbols[s]={"bid":tick.bid,"ask":tick.ask,"time":tick.time,
                        "min_volume":info.volume_min,"volume_step":info.volume_step} if tick and info else None
        return {"status":"READ_ONLY","currency":account.currency,"equity":account.equity,"symbols":symbols}
    finally:
        mt5.shutdown()

