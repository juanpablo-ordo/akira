"""Read-only MT5 actor. Never sends or modifies orders in this evaluation build."""
import time, threading
from .market import Bar
from .core import SYMBOLS, FRAMES
from .account_policy import mode
from .connectivity import initialize

_LOCK=threading.Lock()

def market_snapshot(frames):
    import MetaTrader5 as mt5
    with _LOCK:
        if not initialize(mt5):
            raise RuntimeError("MT5: "+str(mt5.last_error()))
        try:
            terminal=mt5.terminal_info()
            if terminal is None or not terminal.connected:raise RuntimeError('MT5 sin conexión al bróker')
            account=mt5.account_info()
            if account is None: raise RuntimeError("MT5 sin cuenta")
            positions=mt5.positions_get(); orders=mt5.orders_get()
            if positions is None or orders is None: raise RuntimeError("No se pudo conciliar posiciones y pendientes")
            result={"time":time.time(),"account_id":[int(account.login),str(account.server),mode(mt5,account)],"account_mode":mode(mt5,account),"currency":account.currency,"balance":account.balance,"equity":account.equity,"margin":account.margin,"margin_free":account.margin_free,"margin_level":account.margin_level,"trade_allowed":bool(account.trade_allowed and account.trade_expert),
                    "positions":[{"symbol":p.symbol,"ticket":p.ticket,"volume":p.volume,"open":p.price_open,"sl":p.sl,"tp":p.tp,"profit":p.profit} for p in positions],
                    "orders":[{"symbol":p.symbol,"ticket":p.ticket,"volume":p.volume_current,"entry":p.price_open,"sl":p.sl,"tp":p.tp} for p in orders],
                    "symbols":{}}
            for symbol in SYMBOLS:
                try:
                    if not mt5.symbol_select(symbol,True): raise RuntimeError("Símbolo no disponible")
                    requested=frames[symbol]
                    if isinstance(requested,str):requested=(requested,)
                    tf=requested[0]; span=FRAMES[tf]
                    rate=mt5.copy_rates_from_pos(symbol,getattr(mt5,"TIMEFRAME_"+tf),1,240)
                    tick=mt5.symbol_info_tick(symbol); spec=mt5.symbol_info(symbol)
                    if rate is None or tick is None or spec is None: raise RuntimeError("Datos no disponibles")
                    bars=[Bar(int(r["time"]),float(r["open"]),float(r["high"]),float(r["low"]),float(r["close"]),float(r["tick_volume"])) for r in rate if int(r["time"])+span<=result["time"]]
                    higher={}
                    for frame in FRAMES:
                        if frame==tf or (frame not in requested and frame not in ("H1","H4")):continue
                        raw=mt5.copy_rates_from_pos(symbol,getattr(mt5,"TIMEFRAME_"+frame),1,180)
                        if raw is not None:
                            higher[frame]=[Bar(int(x["time"]),float(x["open"]),float(x["high"]),float(x["low"]),float(x["close"]),float(x["tick_volume"])) for x in raw if int(x["time"])+FRAMES[frame]<=result["time"]]
                    histories={tf:bars,**higher}
                    result["symbols"][symbol]={"histories":histories,"higher":{f:v for f,v in higher.items() if FRAMES[f]>span},"bars":bars,"frame":tf,"bid":tick.bid,"ask":tick.ask,"tick_time":tick.time,
                        "volume_min":spec.volume_min,"volume_step":spec.volume_step,"volume_max":spec.volume_max,
                        "digits":getattr(spec,"digits",2),"point":spec.point,"tick_size":spec.trade_tick_size,"tick_value":spec.trade_tick_value,"swap_mode":getattr(spec,"swap_mode",None),"swap_long":getattr(spec,"swap_long",None),"swap_short":getattr(spec,"swap_short",None),"swap_rollover3days":getattr(spec,"swap_rollover3days",None),"trade_mode":getattr(spec,"trade_mode",None),"source":"MT5"}
                except Exception as e:
                    result["symbols"][symbol]={"error":str(e)}
            return result
        finally: mt5.shutdown()

def research_history(symbol,frame,expected,count=1500):
    import MetaTrader5 as mt5
    if symbol not in SYMBOLS or frame not in FRAMES or not 700<=count<=3000:raise ValueError("Solicitud de historial inválida")
    with _LOCK:
        if not initialize(mt5):raise RuntimeError("MT5 no disponible")
        try:
            a=mt5.account_info()
            if not a or (a.login,a.server,mode(mt5,a))!=tuple(expected):raise RuntimeError("Cuenta cambió")
            if not mt5.symbol_select(symbol,True):raise RuntimeError("Símbolo no disponible")
            raw=mt5.copy_rates_from_pos(symbol,getattr(mt5,"TIMEFRAME_"+frame),1,count)
            if raw is None:raise RuntimeError("Historial no disponible")
            now=time.time()
            return [Bar(int(r["time"]),float(r["open"]),float(r["high"]),float(r["low"]),float(r["close"]),float(r["tick_volume"])) for r in raw if int(r["time"])+FRAMES[frame]<=now]
        finally:mt5.shutdown()

def tick_history(symbol,frame,expected,days=3):
    from datetime import datetime,timezone,timedelta
    from .tick_lab import Tick
    import MetaTrader5 as mt5
    if symbol not in SYMBOLS or frame not in FRAMES or days not in (1,3,7):raise ValueError("Solicitud inválida")
    end=datetime.now(timezone.utc);start=end-timedelta(days=days)
    def check():
        a=mt5.account_info()
        if not a or (a.login,a.server,mode(mt5,a))!=tuple(expected):raise RuntimeError("Cuenta cambió")
        if not mt5.symbol_select(symbol,True):raise RuntimeError("Símbolo no disponible")
    with _LOCK:
        if not initialize(mt5):raise RuntimeError("MT5 no disponible")
        try:
            check();raw=mt5.copy_rates_range(symbol,getattr(mt5,"TIMEFRAME_"+frame),start-timedelta(seconds=FRAMES[frame]*240),end)
            if raw is None:raise RuntimeError("Velas no disponibles")
            bars=[Bar(int(r["time"]),float(r["open"]),float(r["high"]),float(r["low"]),float(r["close"]),float(r["tick_volume"])) for r in raw if int(r["time"])+FRAMES[frame]<=end.timestamp()]
        finally:mt5.shutdown()
    ticks=[];cursor=start
    while cursor<end:
        until=min(end,cursor+timedelta(hours=3))
        with _LOCK:
            if not initialize(mt5):raise RuntimeError("MT5 no disponible")
            try:
                check();raw=mt5.copy_ticks_range(symbol,cursor,until,mt5.COPY_TICKS_INFO)
                if raw is None:raise RuntimeError("Ticks no disponibles")
                for r in raw:
                    ms=int(r["time_msc"])
                    if not cursor.timestamp()*1000<=ms<until.timestamp()*1000:continue
                    if float(r["bid"])>0 and float(r["ask"])>=float(r["bid"]):ticks.append(Tick(ms,float(r["bid"]),float(r["ask"])))
                    if len(ticks)>1_500_000:raise RuntimeError("Historial superior a 1.5 millones de ticks; selecciona menos días")
            finally:mt5.shutdown()
        cursor=until
    return bars,ticks

def daily_closes(expected):
    import MetaTrader5 as mt5
    from datetime import datetime,timezone
    with _LOCK:
        if not initialize(mt5):raise RuntimeError("MT5 no disponible")
        try:
            a=mt5.account_info()
            if not a or (a.login,a.server,mode(mt5,a))!=tuple(expected):raise RuntimeError("Cuenta cambió")
            out={}
            for symbol in SYMBOLS:
                if not mt5.symbol_select(symbol,True):continue
                raw=mt5.copy_rates_from_pos(symbol,mt5.TIMEFRAME_D1,1,130)
                if raw is None:continue
                out[symbol]={datetime.fromtimestamp(int(r["time"]),timezone.utc).date().isoformat():float(r["close"]) for r in raw}
            return out
        finally:mt5.shutdown()
