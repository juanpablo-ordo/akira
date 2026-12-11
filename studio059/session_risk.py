"""UTC session guard from broker-confirmed deal history. USD demo only.
A daily realized loss limit blocks new entries, not existing protection.
"""
from datetime import datetime,timezone,timedelta
from math import isfinite
from .core import FRAMES,SYMBOLS

def session(m,now=None):
    now=now or datetime.now(timezone.utc)
    start=now.replace(hour=0,minute=0,second=0,microsecond=0)
    history=m.history_deals_get(start-timedelta(days=1),now)
    if history is None:raise RuntimeError("Historial MT5 no disponible")
    net=0.;gross_losses=0.;loss_by_symbol={};last_loss={}
    start_ts=start.timestamp()
    trade_types=(m.DEAL_TYPE_BUY,m.DEAL_TYPE_SELL)
    exit_types=(m.DEAL_ENTRY_OUT,m.DEAL_ENTRY_INOUT,m.DEAL_ENTRY_OUT_BY)
    for d in history:
        if d.type not in trade_types:continue
        stamp=float(d.time)
        fields=[float(d.profit),float(d.commission),float(d.swap),float(d.fee)]
        if not all(isfinite(x) for x in [stamp,*fields]):raise ValueError("Historial no finito")
        amount=sum(fields)
        if stamp>=start_ts:
            net+=amount
            gross_losses+=max(0,-amount)
            loss_by_symbol[d.symbol]=loss_by_symbol.get(d.symbol,0)+amount
        if d.entry in exit_types and d.symbol in SYMBOLS and amount<0:
            prev=last_loss.get(d.symbol)
            if not prev or stamp>prev[1]:last_loss[d.symbol]=(d.ticket,stamp)
    return {"utc_date":start.date().isoformat(),"net_usd":net,"gross_debit_usd":gross_losses,
            "by_symbol":loss_by_symbol,"last_loss":last_loss,
            "basis":"Deals BUY/SELL; incluye comisión/swap/fee en esos deals; excluye depósitos y cargos separados."}

