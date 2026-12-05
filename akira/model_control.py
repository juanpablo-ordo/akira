"""Owned local server lifecycle, no shell, no download, no third-party process kills."""
import subprocess, threading, time, os, json
from pathlib import Path
from urllib.request import build_opener,ProxyHandler

class LocalModel:
    def __init__(self):
        self.lock=threading.RLock();self.proc=None;self.args=None;self.started=0;self.last_restart=0;self.failures=0
        self.opener=build_opener(ProxyHandler({}))
    def launch(self,exe,model,threads=4,context=2048,layers=0):
        exe=Path(exe);model=Path(model)
        if not exe.is_file() or not model.is_file() or model.suffix.lower()!=".gguf":
            raise ValueError("Selecciona servidor y modelo GGUF existentes")
        if not 1<=threads<=32 or not 1024<=context<=8192 or not 0<=layers<=100:
            raise ValueError("Perfil de inferencia inválido")
        with self.lock:
            self.stop()
            self.args=[str(exe.resolve()),"-m",str(model.resolve()),"--host","127.0.0.1","--port","8080",
                       "-t",str(threads),"-c",str(context),"-ngl",str(layers)]
            self._start()
    def _start(self):
        self.proc=subprocess.Popen(self.args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                                  creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        self.started=time.monotonic();self.failures=0
    def healthy(self):
        try:
            with self.opener.open("http://127.0.0.1:8080/health",timeout=2) as r:
                return json.loads(r.read(20000)).get("status")=="ok"
        except Exception:return False
    def watchdog(self):
        with self.lock:
            if self.proc is None:return "No gestionado"
            now=time.monotonic()
            if self.proc.poll() is None and self.healthy():self.failures=0;return "Modelo disponible"
            if now-self.started<90 and self.proc.poll() is None:return "Cargando modelo"
            self.failures+=1
            if self.failures<3 or now-self.last_restart<120:return "Modelo degradado"
            self.stop();self.last_restart=now;self._start();return "Reinicio del servidor propio"
    def stop(self):
        with self.lock:
            if self.proc is None:return
            if self.proc.poll() is None:
                self.proc.terminate()
                try:self.proc.wait(timeout=4)
                except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait(timeout=4)
            self.proc=None
