"""Conservative automatic hardware recommendations. No GPU capacity guessed."""
import os,subprocess,ctypes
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
