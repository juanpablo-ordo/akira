"""Conservative swap estimate from supported MT5 contract units."""
from math import ceil,isfinite
from .currency import conversion
def estimate(m,info,side,fx,price,days):
    if side not in (-1,1) or not isfinite(days) or days<0:raise ValueError("Horizonte de financiación inválido")
    mode=info.swap_mode;raw=float(info.swap_long if side==1 else info.swap_short)
    if not isfinite(raw):raise ValueError("Swap no finito")
    if days==0 or mode==getattr(m,"SYMBOL_SWAP_MODE_DISABLED",0):return 0.
    debit=max(0.,-raw)
    if mode==getattr(m,"SYMBOL_SWAP_MODE_POINTS",1):
        unit=info.point;exit=price-side*debit*unit
        if not isfinite(exit) or exit<=0 or not isfinite(unit) or unit<=0:raise ValueError("Geometría swap inválida")
        if debit==0:daily=0.
        else:
            value=m.order_calc_profit(m.ORDER_TYPE_BUY if side==1 else m.ORDER_TYPE_SELL,info.name,1.,price,exit)
            if value is None or not isfinite(value) or value>=0:raise ValueError("Conversión swap points no verificable")
            daily=fx.loss(-value)
    elif mode==getattr(m,"SYMBOL_SWAP_MODE_CURRENCY_DEPOSIT",4):daily=fx.loss(debit)
    elif mode==getattr(m,"SYMBOL_SWAP_MODE_CURRENCY_SYMBOL",2):daily=conversion(m,info.currency_base).loss(debit)
    elif mode==getattr(m,"SYMBOL_SWAP_MODE_CURRENCY_MARGIN",3):daily=conversion(m,info.currency_margin).loss(debit)
    else:raise ValueError("Modo swap no admitido en estimación automática; configura financiación manual")
    return daily*(ceil(days)+2*ceil(days/7))
def budget(m,info,profile,fx,price,side=None):
    manual=profile.carry_usd_per_lot_day*profile.carry_budget_days
    if not profile.broker_swap:return manual
    sides=(side,) if side is not None else (1,-1)
    return max(manual,*(estimate(m,info,s,fx,price,profile.carry_budget_days) for s in sides))

