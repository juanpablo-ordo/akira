"""Read-only MT5 selection and HTTPS connectivity probe. No credentials stored."""
from pathlib import Path
from urllib.request import urlopen,Request
from urllib.error import HTTPError
import threading
_lock=threading.RLock()
_terminal=""
def configure_terminal(path=""):
    global _terminal
    if path:
        p=Path(path)
        if p.name.casefold() not in ("terminal64.exe","terminal.exe") or not p.is_file():raise ValueError("Selecciona terminal64.exe de MetaTrader 5")
        path=str(p.resolve())
    with _lock:_terminal=path
def initialize(api,timeout=4000):
    with _lock:path=_terminal
    return api.initialize(path,timeout=timeout) if path else api.initialize(timeout=timeout)
def network_probe():
    for url in ("https://www.microsoft.com/","https://www.google.com/generate_204"):
        try:
            with urlopen(Request(url,method="HEAD",headers={"User-Agent":"AKIRA-connectivity"}),timeout=4):
                return {"reachable":True,"message":"Internet disponible (HTTPS)"}
        except HTTPError:return {"reachable":True,"message":"Internet disponible (respuesta HTTPS)"}
        except Exception:pass
    return {"reachable":False,"message":"Sin conexión HTTPS verificable. Revisa Internet."}

