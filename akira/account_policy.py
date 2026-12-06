"""MT5 account mode is determined by the broker, not by a UI switch."""
from math import isfinite
def mode(m,a):
    if a is None:return "DISCONNECTED"
    if a.trade_mode==getattr(m,"ACCOUNT_TRADE_MODE_DEMO",0):return "DEMO"
    if a.trade_mode==getattr(m,"ACCOUNT_TRADE_MODE_REAL",2):return "REAL"
    return "UNSUPPORTED"
def identity(m,a):
    kind=mode(m,a)
    if kind not in ("DEMO","REAL") or a.currency!="USD":
        raise RuntimeError("Se requiere cuenta MT5 demo o real en USD; otras monedas aún no admitidas")
    return (int(a.login),str(a.server),kind)
def capital_budget(a,kind,external_risk,daily_loss):
    """Extra conservative capital ceilings on real accounts, never raises user limits."""
    capital=min(float(a.balance),float(a.equity))
    if not isfinite(capital) or capital<=0:return 0.
    if kind!="REAL":return float(a.equity)
    return max(0.,min(capital*.01,capital*.02-external_risk,capital*.03-daily_loss-external_risk))
