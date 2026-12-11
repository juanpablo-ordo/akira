"""Explicit registration of major USD currency pairs in the classic risk profile."""
import re
from math import isfinite

MAJORS = ('EURUSD','GBPUSD','USDJPY','USDCHF','USDCAD','AUDUSD','NZDUSD')


def major(symbol):
    if not isinstance(symbol, str) or not re.fullmatch(r'[A-Za-z0-9_]{6,19}', symbol):
        return None
    pair = symbol[:6].upper()
    return pair if pair in MAJORS else None


def confirm_contract(info, symbol):
    pair = major(symbol)
    if not pair or info is None:
        return False
    currencies = (str(getattr(info, 'currency_base', '')), str(getattr(info, 'currency_profit', '')))
    if currencies != (pair[:3], pair[3:]) or getattr(info, 'trade_mode', 0) not in (1, 2, 4):
        return False
    for key in ('point','trade_tick_size','trade_contract_size','volume_min','volume_step'):
        value = getattr(info,key,0)
        if not isinstance(value,(float,int)) or not isfinite(value) or value <= 0:
            return False
    return True
