"""Owned local server lifecycle, no shell, no download, no third-party process kills."""
import subprocess, threading, time, os, json, secrets, socket
from collections import deque
from pathlib import Path
from urllib.request import build_opener,ProxyHandler,Request
from .assistant import diagnostics,clear_diagnostics,NoRedirect,configure_runtime,runtime_state

class LocalModel:
    def __init__(self,port=8080,publish=True):
        self.port=int(port);self.publish=publish;self.key=None;self.slots=1;self.lock=threading.RLock();self.proc=None;self.args=None;self.started=0;self.last_restart=0;self.failures=0
        self.vision=False;self.ready=False
        self.opener=build_opener(ProxyHandler({}),NoRedirect());self.logs=deque(maxlen=160);self.log_lock=threading.Lock();self.restarts=0;self.last_error=None;self.restart_times=deque(maxlen=12);self.recovery_blocked=False;self.fallback_used=False
    def launch(self,exe,model,threads=4,context=2048,layers=0,slots=1,projector=None):
        exe=Path(exe);model=Path(model)
        if not exe.is_file() or not model.is_file() or model.suffix.lower()!=".gguf":
            raise ValueError("Selecciona servidor y modelo GGUF existentes")
        if not 1<=threads<=32 or not 1024<=context<=8192 or not 0<=layers<=100 or slots not in (1,2) or context*slots>16384:
            raise ValueError("Perfil de inferencia inválido")
        if projector is not None and (not Path(projector).is_file() or Path(projector).suffix.lower()!='.gguf'):raise ValueError('Proyector visual inválido')
        with self.lock:
            self.stop();self.vision=bool(projector)
            if self.publish:
                # Pick a free private loopback port; never kill another server.
                with socket.socket() as sock:
                    sock.bind(('127.0.0.1',0));self.port=sock.getsockname()[1]
            self.restart_times.clear();self.recovery_blocked=False;self.fallback_used=False;self.last_error=None
            self.slots=slots;self.key=secrets.token_urlsafe(32)
            self.args=[str(exe.resolve()),"-m",str(model.resolve()),"--host","127.0.0.1","--port",str(self.port),
                       "-t",str(threads),"-c",str(context*slots),"-ngl",str(layers),"--parallel",str(slots),"--alias",model.name]
            if projector:self.args+=["--mmproj",str(Path(projector).resolve())]
            self._start()
    def _start(self):
        # Refuse foreign listener; authenticate requests to this owned process.
        with socket.socket() as probe:
            probe.settimeout(.5)
            if probe.connect_ex(("127.0.0.1",self.port))==0:raise RuntimeError("Puerto local ocupado; no se detendrá un proceso ajeno")
        self.proc=subprocess.Popen(self.args+["--api-key",self.key],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",
                                  creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        self.started=time.monotonic();self.failures=0;self.last_error=None;self.ready=False
        if self.publish:clear_diagnostics();configure_runtime(self.slots,self.key,self.port,int(self.args[self.args.index('-c')+1])//self.slots)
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
            return {"pid":self.proc.pid if self.proc else None,"exit_code":self.proc.poll() if self.proc else None,"args":self.args,"restart_count":self.restarts,"failures":self.failures,"recovery_blocked":self.recovery_blocked,"fallback_used":self.fallback_used,"last_error":self.last_error,"queue":runtime_state(),"log_tail":list(self.logs)}
    def repair(self):
        with self.lock:
            if not self.args:raise RuntimeError("Inicia o selecciona primero el modelo")
            self.stop();self.restart_times.clear();self.recovery_blocked=False;self.restarts+=1;self.key=secrets.token_urlsafe(32);self._start();return "Servidor propio reiniciado"
    def healthy(self):
        try:
            if not self.proc or self.proc.poll() is not None:return False
            with self.opener.open(Request(f"http://127.0.0.1:{self.port}/health",headers={"Authorization":"Bearer "+self.key}),timeout=2) as r:
                if json.loads(r.read(20000)).get("status")!="ok":return False
            with self.opener.open(Request(f"http://127.0.0.1:{self.port}/v1/models",headers={"Authorization":"Bearer "+self.key}),timeout=2) as r:
                expected=self.args[self.args.index("--alias")+1];return any(x.get("id")==expected for x in json.loads(r.read(20000)).get("data",[]))
        except Exception:return False
    def _recover(self,reason,now):
        self.restart_times=deque((x for x in self.restart_times if now-x<900),maxlen=12)
        if len(self.restart_times)>=3:
            self.stop();self.recovery_blocked=True;self.last_error=reason
            return "RECUPERACIÓN BLOQUEADA · tres reinicios en 15 min; revisa diagnóstico. Protección MT5 independiente."
        self.restart_times.append(now);self.last_restart=now;self.restarts+=1
        self.stop()
        # Prefer the bundled CPU binary when recovering a bundled Vulkan server.
        layers=int(self.args[self.args.index("-ngl")+1]);slots=int(self.args[self.args.index("--parallel")+1])
        if not self.fallback_used and (layers>0 or slots>1):
            self.args[self.args.index("-ngl")+1]="0";self.args[self.args.index("--parallel")+1]="1"
            exe=Path(self.args[0]);vulkan=next((p for p in exe.parents if p.name=="vulkan" and p.parent.name=="components"),None)
            if vulkan:
                cpu=next((vulkan.parent/"cpu").rglob("llama-server.exe"),None)
                if cpu:self.args[0]=str(cpu.resolve())
            self.args[self.args.index("-c")+1]=str(min(2048,int(self.args[self.args.index("-c")+1])//slots))
            self.slots=1;self.fallback_used=True
        self.key=secrets.token_urlsafe(32)
        try:self._start()
        except Exception as e:
            self.last_error=type(e).__name__;self.recovery_blocked=True
            return "No se pudo recuperar el cerebro; revisa diagnóstico y repara manualmente"
        self.last_error=reason
        return "Reinicio controlado: "+reason+(" · perfil CPU/1 slot" if self.fallback_used else "")
    def watchdog(self):
        with self.lock:
            if self.recovery_blocked:return "Recuperación detenida; requiere reparación manual"
            if self.proc is None:return "No gestionado"
            now=time.monotonic();running=self.proc.poll() is None;queue=runtime_state()
            if running and self.healthy():
                recent=[x for x in diagnostics() if x.get("epoch")==queue["epoch"] and time.time()-x["stamp"]<600][-2:]
                if len(recent)==2 and all(x["status"] in ("GENERATION_TIMEOUT","MODEL_DISCONNECTED","HTTP_503") for x in recent):
                    if not queue["active"] and now-self.last_restart>=120:return self._recover("fallos de generación consecutivos",now)
                    return "Generación degradada · recuperación en espera"
                self.failures=0;self.ready=True
                return "Modelo disponible · "+str(queue["active"])+" activas / "+str(queue["waiting"])+" en cola"
            self.ready=False
            if running and now-self.started<180:return "Cargando modelo"
            if running and queue["active"]:return "Modelo ocupado · esperando generación acotada"
            self.failures+=1
            if self.failures<3 or now-self.last_restart<120:return "Modelo degradado · comprobando conexión"
            return self._recover("servidor no disponible",now)
    def stop(self):
        with self.lock:
            self.ready=False
            if self.proc is None:return
            if self.proc.poll() is None:
                self.proc.terminate()
                try:self.proc.wait(timeout=4)
                except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait(timeout=4)
            self.proc=None
            if self.publish:configure_runtime()

