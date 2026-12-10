"""Conservative automatic hardware recommendations. No GPU capacity guessed."""
import os,subprocess,ctypes,sys
from pathlib import Path
def detect():
    ram=None;available=None;gpu=None
    if os.name=="nt":
        class Mem(ctypes.Structure):
            _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in ("total","available","page","pagefree","virtual","virtualfree","extended")]
        s=Mem();s.length=ctypes.sizeof(s)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)):
            ram=round(s.total/1024**3,2);available=round(s.available/1024**3,2)
    try:
        r=subprocess.run(["nvidia-smi","--query-gpu=name,memory.total,memory.free","--format=csv,noheader,nounits"],capture_output=True,text=True,timeout=4,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if r.returncode==0:
            g=[]
            for line in r.stdout.splitlines():
                name,total,free=line.rsplit(",",2);g.append({"name":name.strip(),"total_mib":int(total.strip()),"free_mib":int(free.strip())})
            if g:gpu=max(g,key=lambda x:x["free_mib"])
    except (OSError,ValueError,subprocess.SubprocessError):pass
    cpu=os.cpu_count() or 2
    layers=0 if not gpu else 6 if gpu["free_mib"]>=1400 else 0
    if gpu and gpu["free_mib"]>=3000:layers=16
    if gpu and gpu["free_mib"]>=5500:layers=32
    return {"logical_cpu":cpu,"ram_gib":ram,"available_ram_gib":available,"nvidia":gpu,"suggested_threads":max(1,min(8,cpu//2 or 1)),"suggested_context":2048 if cpu<=4 or available is None or available<6 else 4096,"suggested_gpu_layers":layers,"note":"Orientativo para modelo ligero; GPU AMD/Intel no detectada por nvidia-smi. Vulkan debe comprobarse en ejecución."}

def select_model(hardware,gemma_present):
    available=hardware.get("available_ram_gib")
    offline=bool(getattr(sys,'frozen',False) and not (Path(sys.executable).parent/'components'/'qwen2.5-1.5b-instruct-q4_k_m.gguf').is_file())
    if offline and gemma_present:
        if available is None or available<4:raise RuntimeError('Gemma incluida requiere al menos 4 GB de RAM disponibles. Cierra aplicaciones antes de iniciar la IA.')
        return {"model":"gemma","threads":hardware["suggested_threads"],"context":2048 if available>=8 else 1024,"slots":1,"layers":hardware.get("suggested_gpu_layers",0) if available>=8 else 0,"reason":"Gemma incluida en instalador offline; Qwen no instalado"}
    gpu=hardware.get("nvidia") or {};free=gpu.get("free_mib",0)
    # Conservative sizing, not a measured throughput comparison.
    strong=bool(gemma_present and available is not None and available>=8 and hardware["logical_cpu"]>=4)
    choice="gemma" if strong else "qwen"
    layers=hardware["suggested_gpu_layers"]
    if strong:layers=0 if free<2200 else 8 if free<4500 else 20 if free<6500 else 32
    return {"model":choice,"threads":hardware["suggested_threads"],"context":2048 if gpu and gpu.get("total_mib",0)<=4096 else 4096 if strong else hardware["suggested_context"],"slots":1 if gpu and gpu.get("total_mib",0)<=4096 else 1,"layers":layers,"reason":"Estimated available memory; manual override remains available"}

def telemetry():
    result=detect()
    result["gpu_telemetry"]=None
    try:
        r=subprocess.run(["nvidia-smi","--query-gpu=name,temperature.gpu,power.draw,utilization.gpu,utilization.memory","--format=csv,noheader,nounits"],capture_output=True,text=True,timeout=4,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if r.returncode==0:
            rows=[]
            for line in r.stdout.splitlines():
                name,temp,power,gpu,mem=line.rsplit(",",4)
                def num(s):
                    try:return float(s.strip())
                    except ValueError:return None
                rows.append({"name":name.strip(),"temperature_c":num(temp),"power_w":num(power),"gpu_pct":num(gpu),"memory_controller_pct":num(mem)})
            result["gpu_telemetry"]=rows
    except (OSError,ValueError,subprocess.SubprocessError):pass
    result["cpu_temperature_c"]=None
    result["note"]="NVIDIA telemetry when exposed by driver; CPU temperature not available from this adapter"
    return result

