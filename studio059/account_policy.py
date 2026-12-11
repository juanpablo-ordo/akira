"""MT5 account mode is determined by the broker, not by a UI switch."""
from math import isfinite
def mode(m,a):
    if a is None:return "DISCONNECTED"
    if a.trade_mode==getattr(m,"ACCOUNT_TRADE_MODE_DEMO",0):return "DEMO"
    if a.trade_mode==getattr(m,"ACCOUNT_TRADE_MODE_REAL",2):return "REAL"
    return "UNSUPPORTED"
def identity(m,a):
    kind=mode(m,a)
    if kind not in ("DEMO","REAL"):
        raise RuntimeError("Se requiere cuenta MT5 demo o real")
    return (int(a.login),str(a.server),kind)
def capital_budget(a,kind,external_risk,daily_loss,usd_lower=1.0):
    """Extra conservative capital ceilings on real accounts, never raises user limits."""
    capital=min(float(a.balance),float(a.equity))*usd_lower
    if not isfinite(capital) or capital<=0:return 0.
    if kind!="REAL":return float(a.equity)*usd_lower
    return max(0.,min(capital*.01,capital*.02-external_risk,capital*.03-daily_loss-external_risk))

