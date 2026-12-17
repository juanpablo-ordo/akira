"""Installed llama.cpp process supervision with bundled CPU/model recovery.

Never terminates Ollama or arbitrary llama-server processes. This class only
owns subprocesses launched by this specific AkiraAssistant instance. Localhost
only; zero network/model downloads; financial Engine never imports this module.
"""
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
import os, re, socket, subprocess, sys, threading, time, weakref, json
from urllib.parse import urlsplit, urlunsplit
from urllib.request import urlopen
from bundled_model import MODEL_NAME,MODEL_PATH,LEGACY_MODEL_NAME

_SHARED=weakref.WeakValueDictionary()
_SHARED_LOCK=threading.Lock()
_VRAM_RESERVE_MIB=1024


def _model_gpu(executable, run=subprocess.run):
    """Use the bundled backend's available devices, including AMD and Intel."""
    if executable.parent.name.lower()=='cpu':
        return None
    kwargs={'capture_output':True,'text':True,'encoding':'utf-8','errors':'replace',
            'timeout':3,'creationflags':getattr(subprocess,'CREATE_NO_WINDOW',0)}
    try:
        probe=run([str(executable),'--list-devices'],**kwargs)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if probe.returncode:
        return None
    devices=[]
    for line in (probe.stdout+'\n'+probe.stderr).splitlines():
        match=re.fullmatch(r'\s*(Vulkan\d+):\s+(.+)\s+\((\d+) MiB, (\d+) MiB free\)\s*',line)
        if match:
            device,name,total,available=match.groups()
            if any(marker in name.casefold() for marker in ('llvmpipe','swiftshader','basic render')):
                continue
            devices.append((device,name,int(total),int(available)))
    if not devices:
        return None

    # Vulkan can report a per-process budget larger than the globally free
    # memory reported by NVIDIA. Account for both when sizing the offload.
    nvidia_free={}
    if any('nvidia' in name.casefold() for _,name,_,_ in devices):
        try:
            probe=run(['nvidia-smi','--query-gpu=name,memory.free','--format=csv,noheader,nounits'],**kwargs)
            if not probe.returncode:
                for line in probe.stdout.splitlines():
                    name,_,available=line.rpartition(',')
                    if available.strip().isdigit():
                        key=name.strip().casefold()
                        free=int(available)
                        nvidia_free[key]=min(nvidia_free.get(key,free),free)
        except (OSError, subprocess.TimeoutExpired):
            pass
    candidates=[]
    for device,name,total,vulkan_free in devices:
        available=min(total,vulkan_free,nvidia_free.get(name.casefold(),vulkan_free))
        # Give the fitter at least 1 GiB beyond the reserve to place tensors
        # and working buffers. Still report recognized cards under pressure.
        fit_target=(vulkan_free-available+_VRAM_RESERVE_MIB
                    if available>=_VRAM_RESERVE_MIB+1024 else None)
        candidates.append({'device':device,'name':name,'available_mib':available,
                           'fit_target_mib':fit_target})
    return max(candidates,key=lambda gpu:gpu['available_mib'])


def shared_runtime(settings,log_root,profile=None):
    """Chat and research must never launch rival servers on the same port."""
    endpoint=str((settings or {}).get('local_endpoint') or 'http://127.0.0.1:18987/v1/chat/completions')
    # One owned runtime per application data directory, even after changing
    # localhost spelling or port. External Ollama is never launched or owned.
    key=(str(Path(log_root).resolve()),'managed' if (settings or {}).get('local_runtime_enabled') else endpoint)
    with _SHARED_LOCK:
        runtime=_SHARED.get(key)
        if runtime is None or runtime._closed:
            runtime=ManagedLlamaProcess(settings,profile=profile,log_root=log_root)
            _SHARED[key]=runtime
        return runtime


def hardware_profile(ram_gb=None, gpu_vram_gb=None, cpu_cores=None):
    """Starting recommendation, not a promise of fixed RAM/VRAM consumption."""
    # Auto mode reads this PC. Unknown GPU memory is zero, not an assumed 8 GB.
    detected={}
    if ram_gb is None or gpu_vram_gb is None:
        from resource_optimizer import desktop_hardware
        detected=desktop_hardware()
    if ram_gb is None:
        # Always inspect the current process memory view. The cached hardware
        # inventory is only a fallback: it can represent another environment.
        try:
            import psutil
            ram_gb=psutil.virtual_memory().total/1073741824
        except (ImportError,OSError,TypeError,ValueError,AttributeError):
            ram_gb=float(detected.get('ram_gb') or 4)
    if cpu_cores is None:
        cpu_cores=os.cpu_count() or 2
        try:
            import psutil
        except ImportError:pass
        else:
            try:cpu_cores=len(psutil.Process().cpu_affinity())
            except (psutil.Error,OSError,AttributeError):pass
    vram=max(0,float(detected.get('gpu_vram_gb') or 0) if gpu_vram_gb is None else float(gpu_vram_gb))
    ram=max(1,float(ram_gb))
    logical=max(1,int(cpu_cores))
    physical=int(detected.get('physical_cores') or max(1,logical//2))
    # Affinity describes logical IDs and may expose only siblings from a
    # smaller set of physical cores. Leave room for MT5, speech and the UI.
    usable=min(physical,logical)
    threads=max(1,usable-2)
    if ram<=9:
        threads=min(2,threads)
    return {
        'model_class':'4B GGUF Q4_K_M' if ram>=16 else '2B GGUF Q4_K_M',
        'context_tokens':4096 if ram>=16 else 2048,
        'gpu_layers':99 if vram>=12 else 12 if vram>=7.5 else 0,
        'cpu_threads':min(8,threads),
        'logical_cores':logical,
        'detected_ram_gb':round(ram,2),
        'detected_gpu_vram_gb':round(vram,2),
        'physical_cores':physical,
        'detected_gpus':detected.get('gpus',[]),
        'dedicated_gpu':bool(detected.get('dedicated_gpu')) or vram>=8,
        'parallel_requests':1,
        'idle_unload_seconds':30,
        'target_model_vram_gb':4.5 if vram>=8 else 0.0,
        'notes':'Presupuesto orientativo. Medir con el Administrador de tareas y ajustar tras pruebas.'
    }


class ManagedLlamaProcess:
    def __init__(self, settings, profile=None, clock=time.monotonic, log_root=None):
        self.settings=settings or {}
        self.profile=profile or hardware_profile()
        self.clock=clock
        self.proc=None
        self.lock=threading.RLock()
        self.active=0
        self.last_use=clock()
        self._watcher=None
        self._force_cpu=False  # Automatic fallback if Vulkan cannot start on this PC.
        self._closed=False
        self.log_path=Path(log_root)/'logs'/'IA_LOCAL.log' if log_root is not None else None
        self.path_resolution={}
        self._launch_command=None;self._requested_command=None
        self._warm_until=0
        self._bound_endpoint=None;self._requested_endpoint=None;self.recovery_detail=''
        self.owner_path=Path(log_root)/'state'/'local_model_owner.json' if log_root is not None else None
        self.thread_generation=threading.local()
        self.generated_at=None;self.generation_count=0
        # None means no device probe has been run for this command yet.
        self._gpu_probe=None
        self._gpu_allowed_at_launch=False
        self._offloaded_layers=None
        self._log_start_offset=None

    def record_generation(self):
        with self.lock:
            self.generated_at=time.time()
            self.generation_count+=1
            command=self._launch_command or []
            if '--model' in command:
                self.last_generated_model=Path(command[command.index('--model')+1]).name
                self.thread_generation.model=self.last_generated_model

    def endpoint_for(self,endpoint):
        return self._bound_endpoint if self._bound_endpoint and self._port(endpoint)==self._port(self._requested_endpoint) else endpoint

    @staticmethod
    def _port_in_use(port):
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as probe:
            probe.settimeout(.15)
            return probe.connect_ex(('127.0.0.1',port))==0

    def _recover_owned_orphan(self):
        """A saved PID alone is never permission to kill: verify identity and parent."""
        if self.owner_path is None:return
        try:
            import psutil
            row=json.loads(self.owner_path.read_text(encoding='utf-8'))
            parent=psutil.Process(int(row['parent_pid'])) if psutil.pid_exists(int(row['parent_pid'])) else None
            if parent is not None and abs(parent.create_time()-float(row['parent_created']))<.01:return
            proc=psutil.Process(int(row['pid']))
            if abs(proc.create_time()-float(row['created']))>=.01:return
            if str(Path(proc.exe()).resolve()).casefold()!=str(Path(row['exe']).resolve()).casefold():return
            if proc.cmdline()!=row['command']:return
            paths=self._paths()
            if not paths or str(paths[1]).casefold()!=str(row['model']).casefold():return
            permitted={str(paths[0]).casefold(),str(paths[0].parent.parent/'cpu'/'llama-server.exe').casefold()}
            if str(Path(proc.exe()).resolve()).casefold() not in permitted:return
            proc.terminate()
            try:proc.wait(timeout=3)
            except psutil.TimeoutExpired:proc.kill();proc.wait(timeout=2)
            self.recovery_detail='Se recuperó el servidor de una sesión anterior de AKIRA.'
            self.owner_path.unlink(missing_ok=True)
        except (OSError,ValueError,KeyError,TypeError,ImportError):return
        except Exception:return  # Access denied leaves the unrelated process untouched.

    def _record_owner(self,command):
        if self.owner_path is None:return
        try:
            import psutil
            from atomic_json import save_atomic_json
            proc=psutil.Process(self.proc.pid);parent=psutil.Process(os.getpid())
            save_atomic_json(self.owner_path,{'pid':proc.pid,'created':proc.create_time(),
                'parent_pid':parent.pid,'parent_created':parent.create_time(),'exe':proc.exe(),
                'command':proc.cmdline(),'model':command[command.index('--model')+1]},lock_attempts=5)
        except Exception:pass

    def _paths(self):
        exe_value=str(self.settings.get('local_runtime_exe') or '').strip()
        model_value=str(self.settings.get('local_runtime_model') or '').strip()
        # Resolve against AKIRA.exe, never the user's current working directory.
        # The bundled files sit next to the application, outside PyInstaller's _internal.
        app_dir=Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parent
        def resolve(value, candidates):
            configured=Path(os.path.expandvars(value)).expanduser() if value else None
            if configured is not None and not configured.is_absolute():configured=app_dir/configured
            if configured is not None and configured.is_file():return configured
            return next((p for p in candidates if p.is_file()),configured or candidates[0])
        exe=resolve(exe_value,[app_dir/'local_ai/bin/llama-server.exe',app_dir/'local_ai/cpu/llama-server.exe'])
        candidates=[app_dir/MODEL_PATH] if not model_value or Path(model_value).name==MODEL_NAME else []
        if model_value and Path(model_value).name==LEGACY_MODEL_NAME:
            # A retained legacy file may follow a moved installation. Recover
            # the same filename, never substitute a custom GGUF with Gemma.
            candidates=[app_dir/'local_ai/models'/LEGACY_MODEL_NAME]
        model=resolve(model_value,candidates)
        self.path_resolution={'executable':str(exe),'model':str(model),'app_dir':str(app_dir)}
        if not (exe.is_file() and model.is_file()):return None
        if exe.suffix.lower() not in ('.exe','') or model.suffix.lower()!='.gguf':return None
        return exe.resolve(),model.resolve()

    def enabled(self):
        return bool(self.settings.get('local_runtime_enabled',False))

    @staticmethod
    def _port(endpoint):
        p=urlsplit(str(endpoint))
        if p.scheme!='http' or p.hostname not in ('127.0.0.1','localhost','::1') or p.path.rstrip('/')!='/v1/chat/completions':
            raise ValueError('IA integrada: solamente se permite una API llama.cpp en localhost')
        return p.port or 80

    def _health(self,port):
        try:
            with urlopen('http://127.0.0.1:'+str(port)+'/health',timeout=.7) as r:
                return int(r.status)==200
        except (OSError,ValueError):return False

    def desktop_policy(self,desktop):
        profile=self.profile
        from resource_optimizer import effective_desktop
        hw={'ram_gb':profile.get('detected_ram_gb',0),'logical_cores':profile.get('logical_cores',0),
            'physical_cores':profile.get('physical_cores',max(1,int(profile.get('logical_cores',0))//2)),
            'dedicated_gpu':bool(profile.get('dedicated_gpu')) or int(profile.get('gpu_layers',0))>0}
        return effective_desktop(desktop,hardware=hw)

    def command(self,endpoint,desktop=None):
        paths=self._paths()
        if paths is None:raise FileNotFoundError('Faltan llama-server.exe y el modelo GGUF. Ejecuta el instalador de AKIRA completo.')
        port=self._port(self.endpoint_for(endpoint));desktop=self.desktop_policy(desktop);profile=self.profile
        ctx=min(8192,max(1024,int(desktop.get('model_context_tokens',profile['context_tokens']))),max(1024,int(desktop.get('memory_budget_mb',3072))*2))
        use_gpu=bool(desktop.get('model_use_gpu',True)) and not self._force_cpu
        selected=self._gpu_probe if use_gpu else None
        gpu=0
        if selected and selected['fit_target_mib'] is None:
            selected=None
        if selected:
            gpu='auto'
        elif use_gpu and self._gpu_probe is None:
            gpu=max(0,int(profile['gpu_layers']))
        exe=paths[0]
        if gpu==0:
            cpu=exe.parent.parent/'cpu'/'llama-server.exe'
            if cpu.is_file():exe=cpu
        if exe.parent.name.lower()=='cpu':gpu=0
        mode=desktop.get('performance_profile','Equilibrado')
        threads=max(1,int(profile['cpu_threads']))
        if mode=='Ahorro de energía':threads=min(1 if 0<int(profile.get('logical_cores',0))<=4 else 2,threads)
        elif mode=='Equilibrado':threads=min(4,threads)
        if selected:
            threads=min(4,threads)
        batch,ubatch=(128,64) if mode=='Ahorro de energía' or threads<=2 else (256,128)
        cache_mb=0 if mode=='Ahorro de energía' else 512 if mode=='Equilibrado' else 1024
        # Load the small bundled CPU model without retaining an mmap of the
        # original weights alongside repacked buffers. Direct I/O also avoids
        # duplicating those weights in the OS file cache where supported.
        gemma_bundle=paths[1].name==MODEL_NAME
        loading=('dio' if gemma_bundle else 'none') if mode=='Ahorro de energía' and gpu==0 else 'mmap'
        command=[str(exe),'--model',str(paths[1]),'--host','127.0.0.1','--port',str(port),
                '--ctx-size',str(ctx),'--n-gpu-layers',str(gpu),
                '--threads',str(threads),'--threads-batch',str(threads),
                '--batch-size',str(batch),'--ubatch-size',str(ubatch),
                '--load-mode',loading,'--cache-ram',str(cache_mb),
                '--poll','0','--poll-batch','0','--parallel','1','--jinja']
        if selected:
            command+=['--device',selected['device'],'--fit-target',str(selected['fit_target_mib'])]
        if mode=='Ahorro de energía' and gpu==0:
            command+=['--flash-attn','on','--cache-type-k','q8_0','--cache-type-v','q8_0']
        return command

    def reconfigure(self,desktop):
        desktop=self.desktop_policy(desktop)
        with self.lock:
            self._idle_override=int(desktop.get('model_keep_alive_seconds',15))
            endpoint=self.settings.get('local_endpoint','http://127.0.0.1:18987/v1/chat/completions')
            self._requested_command=self.command(endpoint,desktop) if self._paths() else None
            use_gpu=bool(desktop.get('model_use_gpu',True)) and not self._force_cpu
            changed=self._launch_command!=self._requested_command or self._gpu_allowed_at_launch!=use_gpu
            if not self.active and self.proc and changed:self._terminate_own()

    def _terminate_own(self):
        proc=self.proc
        if proc is None:return
        self.proc=None
        self._warm_until=0
        if proc.poll() is None:
            try:proc.terminate();proc.wait(timeout=4)
            except (OSError,subprocess.TimeoutExpired):
                if proc.poll() is None:
                    try:proc.kill();proc.wait(timeout=3)
                    except (OSError,subprocess.TimeoutExpired):pass

    def start(self,endpoint,desktop=None):
        if not self.enabled():return False
        if self._closed:raise RuntimeError('La aplicación cerró su motor de IA; no se vuelve a iniciar desde tareas pendientes.')
        with self.lock:
            if self._closed:raise RuntimeError('La aplicación cerró su motor de IA.')
            policy=self.desktop_policy(desktop)
            use_gpu=bool(policy.get('model_use_gpu',True)) and not self._force_cpu
            command=self.command(endpoint,desktop)
            if self.proc and self.proc.poll() is None:
                self._requested_command=command
                changed=command!=self._launch_command or self._gpu_allowed_at_launch!=use_gpu
                if self._launch_command is not None and changed and self.active<=1:self._terminate_own()
                else:self.last_use=self.clock();return True
            self._recover_owned_orphan()
            self._requested_endpoint=endpoint
            port=self._port(endpoint)
            if self._port_in_use(port):
                with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as reservation:
                    reservation.bind(('127.0.0.1',0));free_port=reservation.getsockname()[1]
                parts=urlsplit(endpoint)
                self._bound_endpoint=urlunsplit((parts.scheme,'127.0.0.1:'+str(free_port),parts.path,parts.query,''))
                self.recovery_detail=f'Puerto {port} ocupado; AKIRA usa el puerto local {free_port} sin cerrar el otro servidor.'
            else:self._bound_endpoint=endpoint
            paths=self._paths()
            self._gpu_probe=(_model_gpu(paths[0]) if paths and use_gpu else None) or {}
            command=self.command(endpoint,desktop)
            # Keep the owned model below normal CPU priority so MT5 and Tk
            # retain scheduling preference when the machine is under load.
            flags=getattr(subprocess,'CREATE_NO_WINDOW',0)|getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0)
            stream=None
            try:
                self._offloaded_layers=None
                self._log_start_offset=None
                if self.log_path is not None:
                    self.log_path.parent.mkdir(parents=True,exist_ok=True)
                    if self.log_path.exists() and self.log_path.stat().st_size>4000000:
                        self.log_path.replace(self.log_path.with_suffix('.previous.log'))
                    stream=self.log_path.open('ab',buffering=0)
                    self._log_start_offset=stream.tell()
                    stream.write(('\nINICIO IA '+time.strftime('%Y-%m-%d %H:%M:%S')+'\n').encode('utf-8'))
                self.proc=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=stream or subprocess.DEVNULL,
                    stderr=subprocess.STDOUT,creationflags=flags)
                self._launch_command=list(command);self._requested_command=list(command)
                self._gpu_allowed_at_launch=use_gpu
                self.generated_at=None;self.generation_count=0
                self._record_owner(command)
                if self._closed:
                    self._terminate_own();raise RuntimeError('La aplicación cerró mientras arrancaba el modelo')
            finally:
                if stream is not None:stream.close()
            self.last_use=self.clock()
            if self._watcher is None or not self._watcher.is_alive():
                self._watcher=threading.Thread(target=self._watch,name='AkiraLocalModelIdle',daemon=True)
                self._watcher.start()
        return True

    def _watch(self):
        while True:
            time.sleep(2)
            with self.lock:
                if self.proc is None:return
                idle=int(getattr(self,'_idle_override',self.settings.get('local_runtime_idle_seconds',self.profile['idle_unload_seconds'])))
                idle=max(0,min(900,idle))
                pending=self._launch_command is not None and self._requested_command is not None and self._launch_command!=self._requested_command
                if not self.active and (pending or self.clock()>=self._warm_until and self.clock()-self.last_use>=idle):
                    self._terminate_own()
                    return

    def keep_warm(self,seconds=30):
        """A short conversation lease; never changes saved memory/risk preferences."""
        with self.lock:
            if self._closed or self.proc is None or self.proc.poll() is not None:return False
            self._warm_until=self.clock()+max(0,min(60,int(seconds)))
            return True

    @contextmanager
    def session(self,endpoint,desktop=None,cancel_event=None):
        desktop=self.desktop_policy(desktop)
        if cancel_event is not None and cancel_event.is_set():raise RuntimeError('Análisis detenido por el usuario')
        if not self.enabled():
            yield
            return
        with self.lock:
            self.active+=1
            if desktop and 'model_keep_alive_seconds' in desktop:self._idle_override=max(0,min(600,int(desktop['model_keep_alive_seconds'])))
        try:
            self.start(endpoint,desktop)
            # Give the server a short bootstrap window, never block MT5.
            port=self._port(self.endpoint_for(endpoint))
            preparation=float(self.settings.get('prepare_timeout_seconds',180))
            deadline=self.clock()+preparation
            while self.clock()<deadline and not self._health(port):
                if cancel_event is not None and cancel_event.is_set():raise RuntimeError('Análisis detenido por el usuario')
                with self.lock:
                    if self.proc is None or self.proc.poll() is not None:
                        if (not self._force_cpu and self._gpu_probe
                                and self._gpu_probe['fit_target_mib'] is not None):
                            # Retry only our own process with the CPU binary;
                            # never terminate servers owned by other applications.
                            self._force_cpu=True
                            self.start(endpoint,desktop)
                            port=self._port(self.endpoint_for(endpoint))
                        else:
                            raise RuntimeError('El motor local no pudo iniciar, ni con CPU')
                time.sleep(.4)
            if not self._health(port):raise TimeoutError(f'llama.cpp no completó el inicio en {preparation:g} s')
            self._read_offload_result()
            from akira_local_ai import owned_context
            with owned_context(self.effective_parameters().get('context_tokens') or int((desktop or {}).get('model_context_tokens',self.profile['context_tokens'])),
                               endpoint=self.endpoint_for(endpoint),requested_endpoint=endpoint,on_generation=self.record_generation):yield
        finally:
            with self.lock:
                self.active=max(0,self.active-1)
                self.last_use=self.clock()

    def stop(self):
        with self.lock:
            if self.active:raise RuntimeError('Modelo en uso; no se puede cerrar hasta terminar la respuesta')
            self._terminate_own()

    def shutdown(self):
        """Close only Akira's own inference subprocess during application exit."""
        with self.lock:
            self._closed=True
            self.active=0
            self._terminate_own()

    def shutdown_async(self):
        """Signal the owned child before UI exit; reap without freezing the window."""
        self._closed=True;proc=self.proc;self.proc=None;self.active=0
        if proc is None or proc.poll() is not None:return
        try:proc.terminate()
        except OSError:return
        def reap():
            try:proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                try:proc.kill();proc.wait(timeout=3)
                except (OSError,subprocess.TimeoutExpired):pass
        threading.Thread(target=reap,name='AkiraModelReaper',daemon=True).start()

    def _read_offload_result(self):
        with self.lock:
            if self._offloaded_layers is not None or self._log_start_offset is None:
                return
            try:
                with self.log_path.open('rb') as stream:
                    stream.seek(self._log_start_offset)
                    startup=stream.read(262144)
                match=re.search(rb'offloaded (\d+)/\d+ layers to GPU',startup,re.IGNORECASE)
                if match:
                    self._offloaded_layers=int(match.group(1))
            except OSError:
                pass

    def effective_parameters(self):
        command=self._launch_command or []
        def value(flag):
            try:return int(command[command.index(flag)+1])
            except (ValueError,IndexError):return None
        gpu=self._gpu_probe
        layers=value('--n-gpu-layers')
        if not command:gpu_status=None
        elif self._force_cpu:gpu_status='CPU tras un fallo al iniciar Vulkan.'
        elif not self._gpu_allowed_at_launch:gpu_status='CPU según el perfil activo.'
        elif not gpu:gpu_status='El motor no encontró una GPU Vulkan utilizable.'
        elif gpu['fit_target_mib'] is None:gpu_status='GPU detectada con VRAM libre insuficiente.'
        elif self._offloaded_layers is None:gpu_status='Vulkan seleccionado. Capas en GPU pendientes de confirmar.'
        else:gpu_status=f'Capas confirmadas en GPU: {self._offloaded_layers}.'
        return {'owned_pid':self.proc.pid if self.proc and self.proc.poll() is None else None,
                'context_tokens':value('--ctx-size'),'gpu_layers':self._offloaded_layers if layers is None else layers,
                'cpu_threads':value('--threads'),'gpu_device':gpu['name'] if gpu else None,
                'gpu_available_mib_at_start':gpu['available_mib'] if gpu else None,
                'gpu_status':gpu_status,
                'endpoint':self._bound_endpoint,'recovery_detail':self.recovery_detail,'cpu_fallback':self._force_cpu,
                'generated_at':self.generated_at,'generation_count':self.generation_count,
                'pending_reload':bool(self._requested_command is not None and self._launch_command!=self._requested_command)}
