"""Public market context, independent from the broker. No synthetic liquidation records."""
import json, time, threading, math
from collections import deque
from urllib.request import Request,urlopen
from xml.etree import ElementTree

def fetch_json(url):
    req=Request(url,headers={"User-Agent":"AKIRA/0.5.2 market context"})
    with urlopen(req,timeout=6) as response:
        return json.loads(response.read(2_000_000))
def positive(x):
    v=float(x)
    if not math.isfinite(v) or v<=0: raise ValueError("Nivel inválido")
    return v
def normalize_book(payload):
    if payload.get("retCode")!=0: raise ValueError("Bybit: "+str(payload.get("retMsg")))
    d=payload["result"]
    if d["s"]!="BTCUSDT": raise ValueError("Instrumento incorrecto")
    return {"source":"Bybit BTCUSDT perpetuo, órdenes visibles","time":float(d["ts"])/1000,
            "bids":[[positive(p),positive(q)] for p,q in d["b"]],"asks":[[positive(p),positive(q)] for p,q in d["a"]]}
def book():
    return normalize_book(fetch_json("https://api.bybit.com/v5/market/orderbook?category=linear&symbol=BTCUSDT&limit=50"))
def normalize_liquidations(payload, now=None):
    if payload.get("topic")!="allLiquidation.BTCUSDT": return []
    out=[]
    for r in payload.get("data",[]):
        try:
            t=positive(r["T"])/1000
            if r["s"]!="BTCUSDT" or r["S"] not in ("Buy","Sell"): continue
            if now is not None and abs(t-now)>600: continue
            out.append({"time":t,"price":positive(r["p"]),"quantity":positive(r["v"]),"side":r["S"],"source":"Bybit BTCUSDT"})
        except (KeyError,ValueError,TypeError,OverflowError): continue
    return out
class Liquidations:
    def __init__(self):
        self.rows=deque(maxlen=3000); self.lock=threading.Lock(); self.stop_event=threading.Event()
        self.status="No conectado"; self.thread=None
    def start(self):
        if self.thread and self.thread.is_alive(): return
        self.stop_event.clear()
        with self.lock: self.status="Conectando…"
        self.thread=threading.Thread(target=self.run,daemon=True); self.thread.start()
    def stop(self): self.stop_event.set()
    def connection_status(self):
        with self.lock: return self.status if not self.stop_event.is_set() else "Detenido"
    def snapshot(self):
        with self.lock: return self.status,list(self.rows)
    def run(self):
        from websockets.sync.client import connect
        delay=1
        while not self.stop_event.is_set():
            ws=None
            try:
                ws=connect("wss://stream.bybit.com/v5/public/linear",open_timeout=3,close_timeout=3)
                ws.send(json.dumps({"op":"subscribe","args":["allLiquidation.BTCUSDT"]}))
                with self.lock: self.status="Suscripción solicitada"
                delay=1; last=time.monotonic()
                while not self.stop_event.is_set():
                    if time.monotonic()-last>15:
                        ws.send(json.dumps({"op":"ping"})); last=time.monotonic()
                    try: data=json.loads(ws.recv(timeout=3))
                    except TimeoutError: continue
                    if data.get("op")=="subscribe":
                        if not data.get("success"): raise RuntimeError("Suscripción rechazada")
                        with self.lock: self.status="Conectado; esperando eventos"
                    rows=normalize_liquidations(data,time.time())
                    if rows:
                        with self.lock:
                            self.rows.extend(rows); self.status="Eventos recibidos"
            except Exception as e:
                with self.lock: self.status="Degradado: "+str(e)[:180]
            finally:
                if ws:
                    try: ws.close()
                    except Exception: pass
            if self.stop_event.wait(delay): break
            delay=min(delay*2,30)

def news():
    url="https://www.federalreserve.gov/feeds/press_all.xml"
    with urlopen(Request(url,headers={"User-Agent":"AKIRA/0.5.2"}),timeout=6) as r:
        root=ElementTree.fromstring(r.read(2_000_000))
    return [{"title":i.findtext("title",""),"published":i.findtext("pubDate",""),"link":i.findtext("link",""),"source":"Federal Reserve"} for i in root.findall(".//item")[:12]]

