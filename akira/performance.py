"""Broker-confirmed deal cash flows by period; not simulated or predicted profits."""
from datetime import datetime,timezone,timedelta
from math import isfinite
from .broker import _LOCK
from .connectivity import initialize
from .account_policy import mode
from zoneinfo import ZoneInfo


def day_window(zone,now=None):
    """UTC query bounds for the selected local calendar day, including DST."""
    now=datetime.now(timezone.utc) if now is None else now
    if now.tzinfo is None or now.utcoffset() is None:raise ValueError("Hora sin zona")
    local=now.astimezone(ZoneInfo(zone))
    start=local.replace(hour=0,minute=0,second=0,microsecond=0).astimezone(timezone.utc)
    return start,now.astimezone(timezone.utc)


def daily_report(expected,zone,now=None):
    start,end=day_window(zone,now)
    data=report(1,expected,start=start,end=end)
    return {**data,"timezone":zone,"local_date":end.astimezone(ZoneInfo(zone)).date().isoformat()}
def summarize(rows):
    net=sum(r["net"] for r in rows);gain=sum(max(0,r["net"]) for r in rows);loss=sum(max(0,-r["net"]) for r in rows)
    cumulative=peak=drawdown=0.
    for r in sorted(rows,key=lambda x:(x["time"],x["ticket"])):
        cumulative+=r["net"];peak=max(peak,cumulative);drawdown=max(drawdown,peak-cumulative)
    return {"deals":len(rows),"gross_profit_field":sum(r["profit"] for r in rows),"commission":sum(r["commission"] for r in rows),
            "swap":sum(r["swap"] for r in rows),"fee":sum(r["fee"] for r in rows),"net":net,
            "positive_deal_flows":gain,"negative_deal_flows":loss,"realized_flow_drawdown":drawdown}
def report(days,expected,*,start=None,end=None):
    import MetaTrader5 as m
    if days not in (1,7,30,90):raise ValueError("Periodo inválido")
    with _LOCK:
        if not initialize(m):raise RuntimeError("MT5 desconectado")
        try:
            a=m.account_info()
            if not a or (a.login,a.server,mode(m,a))!=tuple(expected):raise RuntimeError("Cuenta cambió")
            end=datetime.now(timezone.utc) if end is None else end
            start=end-timedelta(days=days) if start is None else start
            if any(d.tzinfo is None or d.utcoffset() is None for d in (start,end)) or start>end:raise ValueError("Intervalo inválido")
            start=start.astimezone(timezone.utc);end=end.astimezone(timezone.utc)
            history=m.history_deals_get(start,end)
            if history is None:raise RuntimeError("Historial no disponible")
            rows=[];other=[]
            for d in history:
                vals=[float(d.profit),float(d.commission),float(d.swap),float(d.fee)]
                if not all(isfinite(v) for v in vals):raise ValueError("Importes no finitos")
                row={"time":float(d.time),"ticket":int(d.ticket),"symbol":str(d.symbol),"position_id":int(d.position_id),
                     "type":int(d.type),"entry":int(d.entry),"volume":float(d.volume),"profit":vals[0],"commission":vals[1],"swap":vals[2],"fee":vals[3],"net":sum(vals)}
                if not start.timestamp()<=row["time"]<=end.timestamp():continue
                if d.type in (m.DEAL_TYPE_BUY,m.DEAL_TYPE_SELL):rows.append(row)
                else:other.append(row)
            rows.sort(key=lambda r:(r["time"],r["ticket"]))
            current=m.account_info()
            if not current or (current.login,current.server,mode(m,current),current.currency)!=(a.login,a.server,mode(m,a),a.currency):raise RuntimeError("Cuenta cambió durante el historial")
            return {"source":"MT5 broker deals","account_mode":mode(m,a),"currency":a.currency,"from_utc":start.isoformat(),"to_utc":end.isoformat(),
                    "summary":summarize(rows),"by_symbol":{s:summarize([r for r in rows if r["symbol"]==s]) for s in sorted({r["symbol"] for r in rows})},
                    "rows":rows,"other_cash_flows":other,
                    "note":"Flujos realizados de deals, incluye entradas con comisión y cierres parciales. No win rate por operación ni drawdown flotante; otros cargos, depósitos y retiros separados."}
        finally:m.shutdown()

def filter_report(data,symbol):
    if symbol=="Todos":return data
    rows=[r for r in data["rows"] if r["symbol"]==symbol]
    return {**data,"filter":symbol,"rows":rows,"summary":summarize(rows),"by_symbol":{symbol:summarize(rows)},"other_cash_flows":[],"note":data["note"]+" Cargos de cuenta no atribuibles excluidos del filtro."}

