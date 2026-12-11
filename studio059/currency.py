"""Fresh broker FX quotes; USD risk limits never silently become account currency."""
from dataclasses import dataclass
from math import isfinite
import time,re
@dataclass(frozen=True)
class Conversion:
    currency:str
    lower:float
    upper:float
    symbol:str
    timestamp:float
    def __post_init__(self):
        if not all(isfinite(x) for x in (self.lower,self.upper,self.timestamp)) or not 0<self.lower<=self.upper:raise ValueError("FX inválido")
    def signed(self,amount):
        if not isfinite(amount):raise ValueError("Importe inválido")
        return amount*(self.lower if amount>=0 else self.upper)
    def loss(self,amount):
        if not isfinite(amount) or amount<0:raise ValueError("Pérdida inválida")
        return amount*self.upper
def conversion(m,currency,now=None):
    now=time.time() if now is None else now
    if currency=="USD":return Conversion("USD",1,1,"USD",now)
    if not isinstance(currency,str) or not re.fullmatch("[A-Z]{3}",currency):raise RuntimeError("Moneda sin conversión USD admitida")
    specs=m.symbols_get()
    if specs is None:raise RuntimeError("Contratos FX no disponibles")
    options=[]
    modes={getattr(m,"SYMBOL_CALC_MODE_FOREX",-101),getattr(m,"SYMBOL_CALC_MODE_FOREX_NO_LEVERAGE",-102)}
    for s in specs:
        pair=(getattr(s,"currency_base",None),getattr(s,"currency_profit",None))
        if pair not in ((currency,"USD"),("USD",currency)) or getattr(s,"trade_calc_mode",None) not in modes:continue
        if not m.symbol_select(s.name,True):continue
        t=m.symbol_info_tick(s.name)
        if not t or not all(isfinite(x) for x in (t.bid,t.ask,t.time)) or not 0<t.bid<=t.ask or not now-60<=t.time<=now+2:continue
        if t.ask/t.bid>1.02:continue
        lo,hi=(t.bid,t.ask) if pair[0]==currency else (1/t.ask,1/t.bid)
        options.append(Conversion(currency,lo,hi,s.name,t.time))
    if not options:raise RuntimeError("Sin cotización FX directa o inversa reciente y verificable; entradas bloqueadas")
    # Widest observed bounds protect against differing spreads among broker aliases.
    return Conversion(currency,min(x.lower for x in options),max(x.upper for x in options),",".join(x.symbol for x in options)[:120],min(x.timestamp for x in options))

