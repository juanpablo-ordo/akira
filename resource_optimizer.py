"""AKIRA UI/AI resource scheduling; never throttles risk, exits, or MT5.

RAM limits are SOFT budgets for Ollama model context and visual caches, not a
Windows kernel guarantee. The user sees this distinction in the optimizer.
"""
from __future__ import annotations
import math
from pathlib import Path
from functools import lru_cache
import time


def detected_nvidia_vram_gb(runner=None):
    """Read dedicated NVIDIA VRAM without truncated Win32 AdapterRAM."""
    import os,re,subprocess
    run=runner or subprocess.run
    paths=['nvidia-smi']
    nv=Path(os.environ.get('ProgramFiles','C:/Program Files'))/'NVIDIA Corporation'/'NVSMI'/'nvidia-smi.exe'
    if nv.is_file():paths.append(str(nv))
    for executable in paths:
        try:
            result=run([executable,'--query-gpu=memory.total','--format=csv,noheader,nounits'],
                       capture_output=True,text=True,errors='replace',timeout=3,
                       creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if result.returncode:continue
            values=[]
            for line in result.stdout.splitlines():
                match=re.fullmatch(r'\s*(\d{3,6})(?:\s+MiB)?\s*',line)
                if match:
                    mb=int(match.group(1))
                    if 512<=mb<=131072:values.append(mb/1024)
            if values:return round(max(values),2)
        except (OSError,subprocess.TimeoutExpired,ValueError,TypeError):continue
    return 0.0


@lru_cache(maxsize=1)
def desktop_hardware():
    try:
        import psutil,platform,os,subprocess,json
        memory=psutil.virtual_memory()
        result={'ram_gb':memory.total/1073741824,'available_ram_gb':memory.available/1073741824,
            'physical_cores':psutil.cpu_count(logical=False) or 0,
            'logical_cores':psutil.cpu_count() or 1,'cpu':platform.processor() or platform.machine(),
            'architecture':platform.machine(),'gpus':[],'dedicated_gpu':False,'gpu_detection':'unavailable'}
        if os.name=='nt':
            try:
                probe=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',
                    'Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM | ConvertTo-Json -Compress'],
                    capture_output=True,text=True,errors='replace',timeout=3,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                data=json.loads(probe.stdout) if probe.returncode==0 else []
                result['gpus']=[g for g in (data if isinstance(data,list) else [data]) if isinstance(g,dict)]
                result['dedicated_gpu']=any(any(n in str(g.get('Name','')).lower() for n in ('nvidia','geforce','quadro','radeon rx','radeon pro','intel arc')) for g in result['gpus'])
                result['gpu_detection']='windows_cim'
            except (OSError,ValueError,subprocess.TimeoutExpired):pass
            vram=detected_nvidia_vram_gb()
            if vram:
                result['gpu_vram_gb']=vram
                result['dedicated_gpu']=True
                result['gpu_detection']='windows_cim+nvidia_smi'
        return result
    except (ImportError,OSError):return {'ram_gb':0,'physical_cores':0,'logical_cores':0}


class ResourceGovernor:
    """Stabilize measured changes before reducing or restoring visual/AI work."""
    def __init__(self,settle=12):
        self.settle=settle
        self.pending=None
        self.since=0
        self.reason=''

    def observe(self,usage,now=None):
        now=time.monotonic() if now is None else now
        battery=usage.get('plugged_in')
        ram=usage.get('available_ram_gb')
        cpu=usage.get('system_cpu_pct')
        temperature=usage.get('temperature_c')
        reason=('Memoria disponible baja' if ram is not None and ram<1.5 else
                'Temperatura alta' if temperature is not None and temperature>=85 else
                'Carga sostenida de CPU' if cpu is not None and cpu>=85 else
                'Equipo en batería' if battery is False else '')
        if reason!=self.pending:
            self.pending, self.since=reason,now
        if now-self.since>=self.settle:self.reason=reason
        return self.reason


RELEASE_GOVERNOR=ResourceGovernor()


def effective_desktop(desktop,hardware=None):
    result=dict(desktop or {});hw=desktop_hardware() if hardware is None else hardware
    result.pop('low_resource_active',None)
    if result.get('resource_policy')=='automatic':
        small=0<float(hw.get('ram_gb',0))<=9
        forced=result.get('low_resource_mode')=='ultra'
        limited=forced or small or bool(RELEASE_GOVERNOR.reason)
        graphics=bool(hw.get('dedicated_gpu'))
        chosen='Ahorro de energía' if limited else 'Rendimiento' if graphics else 'Equilibrado'
        gpu_allowed=bool(result.get('model_use_gpu',True)) and graphics and not limited
        result.update(profile_budget(chosen),performance_profile=chosen,low_resource_active=limited,
                      resource_reason='Ultraligero seleccionado' if forced else RELEASE_GOVERNOR.reason or ('Equipo de hasta 9 GB' if small else
                                       'Acelerador detectado' if graphics else 'Recursos disponibles'))
        result['model_use_gpu']=gpu_allowed
        return result
    mode=result.get('low_resource_mode','auto')
    light=mode=='ultra' or (mode!='off' and 0<float(hw.get('ram_gb',0))<=9 and not hw.get('dedicated_gpu',False))
    active=mode=='ultra' or result.get('adaptive_resources',True) and light
    if active:
        result.update(performance_profile='Ahorro de energía',model_use_gpu=False,
            memory_budget_mb=min(int(result.get('memory_budget_mb',4096)),4096),
            model_context_tokens=min(int(result.get('model_context_tokens',2048)),2048),
            model_keep_alive_seconds=0)
    if active:result['low_resource_active']=True
    return result

PROFILES = {
    'Rendimiento': {'poll_ms': 120, 'render_seconds': .75, 'assistant_seconds': 1.4, 'chart_resize_ms': 150, 'target_fps': 12, 'avatar_ms': 200},
    'Equilibrado': {'poll_ms': 200, 'render_seconds': 1.2, 'assistant_seconds': 2.0, 'chart_resize_ms': 250, 'target_fps': 7, 'avatar_ms': 320},
    'Ahorro de energía': {'poll_ms': 400, 'render_seconds': 2.3, 'assistant_seconds': 4.0, 'chart_resize_ms': 420, 'target_fps': 3, 'avatar_ms': 800},
}

# Applying a named profile now sets *all* assistant budget knobs, not just
# redraw frequency. These are scheduling/soft-model budgets, not process-wide
# RAM/GPU caps, and are never used to throttle orders or the MT5 risk actor.
PROFILE_BUDGETS = {
    'Rendimiento': {'memory_budget_mb': 4096, 'model_context_tokens': 8192,
                    'model_keep_alive_seconds': 60, 'model_use_gpu': True},
    'Equilibrado': {'memory_budget_mb': 4096, 'model_context_tokens': 4096,
                   'model_keep_alive_seconds': 15, 'model_use_gpu': True},
    'Ahorro de energía': {'memory_budget_mb': 4096, 'model_context_tokens': 2048,
                         'model_keep_alive_seconds': 0, 'model_use_gpu': False},
}

def profile_budget(name):
    return dict(PROFILE_BUDGETS.get(str(name), PROFILE_BUDGETS['Equilibrado']))

LIMITS = {'memory_budget_mb': (512, 16384), 'model_context_tokens': (1024, 16384), 'model_keep_alive_seconds': (0, 600)}
DEFAULTS = {'performance_profile': 'Equilibrado', 'memory_budget_mb': 4096, 'model_context_tokens': 4096,
            'model_keep_alive_seconds': 15, 'model_use_gpu': True, 'pause_hidden_animations': True}

def resolve_profile(value):
    return PROFILES.get(str(value), PROFILES['Equilibrado'])

def get_intervals(config):
    return dict(resolve_profile(effective_desktop(config.get('desktop')).get('performance_profile', 'Equilibrado')))

def ui_poll_ms(config, hidden=False, interactive=False):
    if interactive:return 80
    if hidden:return 750
    return {'Ahorro de energía':250,'Equilibrado':120,'Rendimiento':80}.get(
        effective_desktop(config.get('desktop')).get('performance_profile'),120)


def config_limits(config):
    source = effective_desktop(config.get('desktop')) if isinstance(config, dict) else {}
    limits = dict(DEFAULTS)
    for field, (low, high) in LIMITS.items():
        try:
            v = float(source.get(field, limits[field]))
            if math.isfinite(v): limits[field] = int(max(low, min(high, v)))
        except (ValueError, TypeError): pass
    limits['performance_profile'] = str(source.get('performance_profile', 'Equilibrado')) if source.get('performance_profile') in PROFILES else 'Equilibrado'
    limits['model_use_gpu'] = bool(source.get('model_use_gpu', True))
    limits['pause_hidden_animations'] = bool(source.get('pause_hidden_animations', True))
    return limits

def ollama_limits(config, deep=False):
    """Settings supported by Ollama /api/chat, backed by a testable policy."""
    d = config_limits(config)
    # Context uses model memory quadratic in parts of attention. Extra RAM headroom
    # is left for MT5 and the OS; this does NOT impose a system-wide hard cap.
    tokens = min(d['model_context_tokens'], max(1024, d['memory_budget_mb'] * 2))
    if deep: tokens = min(tokens * 2, 16384)
    return ({'num_ctx': int(tokens), **({'num_gpu': 0} if not d['model_use_gpu'] else {})},
            '0s' if d['model_keep_alive_seconds']==0 else str(d['model_keep_alive_seconds'])+'s')

def process_usage():
    """Diagnostic only; no unexpected process termination or kernel memory caps."""
    try:
        import psutil, os
        me = psutil.Process(os.getpid())
        local = round(me.memory_info().rss/1048576)
        providers={'ollama':0,'llama_server':0}
        for proc in psutil.process_iter(['name']):
            name = str(proc.info.get('name') or '').lower()
            # This is observation only. NEVER terminate another app's model process.
            kind = 'llama_server' if ('llama-server' in name or 'llama_server' in name) else 'ollama' if 'ollama' in name else None
            if kind:
                try:
                    memory=proc.info.get('memory_info') or proc.memory_info()
                    providers[kind] += memory.rss
                except Exception:pass
        return {'akira_mb': local, 'ollama_mb': round(providers['ollama']/1048576),
                'llama_server_mb':round(providers['llama_server']/1048576),
                'system_ram_pct': round(psutil.virtual_memory().percent),
                'akira_cpu_pct': round(me.cpu_percent(interval=None), 1),
                'system_cpu_pct': round(psutil.cpu_percent(interval=None), 1),
                'gpu_pct': None}  # No vendor-neutral per-process GPU meter via psutil.
    except (OSError, ImportError, Exception):
        return {'akira_mb': None, 'ollama_mb': None, 'llama_server_mb': None, 'system_ram_pct': None,
                'akira_cpu_pct': None, 'system_cpu_pct': None, 'gpu_pct': None}
