"""Owned local server lifecycle, no shell, no download, no third-party process kills."""
import subprocess, threading, time, os, json, secrets, socket
from collections import deque
from pathlib import Path
from urllib.request import build_opener,ProxyHandler,Request
from .assistant import diagnostics,clear_diagnostics,NoRedirect,configure_runtime

class LocalModel:
    def __init__(self,port=8080,publish=True):
        self.port=int(port);self.publish=publish;self.key=None;self.slots=1;self.lock=threading.RLock();self.proc=None;self.args=None;self.started=0;self.last_restart=0;self.failures=0
        self.opener=build_opener(ProxyHandler({}),NoRedirect());self.logs=deque(maxlen=160);self.log_lock=threading.Lock();self.restarts=0;self.last_error=None
    def launch(self,exe,model,threads=4,context=2048,layers=0,slots=1):
        exe=Path(exe);model=Path(model)
        if not exe.is_file() or not model.is_file() or model.suffix.lower()!=".gguf":
            raise ValueError("Selecciona servidor y modelo GGUF existentes")
        if not 1<=threads<=32 or not 1024<=context<=8192 or not 0<=layers<=100 or slots not in (1,2) or context*slots>16384:
            raise ValueError("Perfil de inferencia inválido")
        with self.lock:
            self.stop()
            self.slots=slots;self.key=secrets.token_urlsafe(32)
            self.args=[str(exe.resolve()),"-m",str(model.resolve()),"--host","127.0.0.1","--port",str(self.port),
                       "-t",str(threads),"-c",str(context*slots),"-ngl",str(layers),"--parallel",str(slots),"--alias",model.name]
            self._start()
    def _start(self):
        # Refuse foreign listener; authenticate requests to this owned process.
        with socket.socket() as probe:
            probe.settimeout(.5)
            if probe.connect_ex(("127.0.0.1",self.port))==0:raise RuntimeError("Puerto local ocupado; no se detendrá un proceso ajeno")
        self.proc=subprocess.Popen(self.args+["--api-key",self.key],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",
                                  creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        self.started=time.monotonic();self.failures=0
        if self.publish:clear_diagnostics();configure_runtime(self.slots,self.key)
        p=self.proc
        threading.Thread(target=self._read_log,args=(p,),daemon=True).start()
    def _read_log(self,p):
        if p.stdout:
            try:
                for line in p.stdout:
                    with self.log_lock:self.logs.append(line.rstrip().replace(self.key or "\\0","[redacted]")[:1000])
            finally:p.stdout.close()
    def diagnostic(self):
        with self.lock,self.log_lock:
            return {"pid":self.proc.pid if self.proc else None,"exit_code":self.proc.poll() if self.proc else None,"args":self.args,"restart_count":self.restarts,"failures":self.failures,"log_tail":list(self.logs)}
    def repair(self):
        with self.lock:
            if not self.args:raise RuntimeError("Inicia o selecciona primero el modelo")
            self.stop();self.restarts+=1;self._start();return "Servidor propio reiniciado"
    def healthy(self):
        try:
            if not self.proc or self.proc.poll() is not None:return False
            with self.opener.open(Request(f"http://127.0.0.1:{self.port}/health",headers={"Authorization":"Bearer "+self.key}),timeout=2) as r:
                if json.loads(r.read(20000)).get("status")!="ok":return False
            with self.opener.open(Request(f"http://127.0.0.1:{self.port}/v1/models",headers={"Authorization":"Bearer "+self.key}),timeout=2) as r:
                expected=self.args[self.args.index("--alias")+1];return any(x.get("id")==expected for x in json.loads(r.read(20000)).get("data",[]))
        except Exception:return False
    def watchdog(self):
        with self.lock:
            if self.proc is None:return "No gestionado"
            now=time.monotonic()
            if self.proc.poll() is None and self.healthy():
                recent=diagnostics()[-3:]
                if len(recent)==3 and all(x["status"]=="ERROR" and x["seconds"]>=70 and time.time()-x["stamp"]<600 for x in recent) and now-self.last_restart>=120:
                    self.stop();self.last_restart=now;self.restarts+=1;self._start();return "Reinicio tras fallos de generación"
                self.failures=0;return "Modelo disponible"
            if now-self.started<90 and self.proc.poll() is None:return "Cargando modelo"
            self.failures+=1
            if self.failures<3 or now-self.last_restart<120:return "Modelo degradado"
            self.stop();self.last_restart=now;self.restarts+=1;self._start();return "Reinicio del servidor propio"
    def stop(self):
        with self.lock:
            if self.proc is None:return
            if self.proc.poll() is None:
                self.proc.terminate()
                try:self.proc.wait(timeout=4)
                except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait(timeout=4)
            self.proc=None
            if self.publish:configure_runtime()
