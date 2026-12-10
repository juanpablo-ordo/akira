"""Current Windows user DPAPI provider vault. No plaintext persisted; never return keys in diagnostics."""
import os,json,tempfile,threading,ctypes
from pathlib import Path
from ctypes import wintypes
KEYS=("AKIRA_AZURE_SPEECH_KEY","AKIRA_AZURE_SPEECH_REGION","AKIRA_YOUTUBE_API_KEY","AKIRA_COINGLASS_API_KEY","AKIRA_HOME_TOKEN")
_lock=threading.RLock();_values={};_path=None
def transform(data,encrypt):
    if os.name!="nt":raise RuntimeError("DPAPI requiere Windows")
    class Blob(ctypes.Structure):
        _fields_=[("cbData",wintypes.DWORD),("pbData",ctypes.POINTER(ctypes.c_ubyte))]
    buf=(ctypes.c_ubyte*len(data)).from_buffer_copy(data);src=Blob(len(data),buf);dst=Blob()
    dll=ctypes.WinDLL("crypt32",use_last_error=True);kernel=ctypes.WinDLL("kernel32")
    fn=dll.CryptProtectData if encrypt else dll.CryptUnprotectData
    fn.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    fn.restype=wintypes.BOOL;kernel.LocalFree.argtypes=[ctypes.c_void_p];kernel.LocalFree.restype=ctypes.c_void_p
    try:
        if not fn(ctypes.byref(src),None,None,None,None,1,ctypes.byref(dst)):raise OSError("DPAPI no pudo procesar credenciales")
        return ctypes.string_at(dst.pbData,dst.cbData)
    finally:
        ctypes.memset(buf,0,len(data))
        if dst.pbData:
            ctypes.memset(dst.pbData,0,dst.cbData);kernel.LocalFree(ctypes.cast(dst.pbData,ctypes.c_void_p))
def load(root):
    global _path,_values
    with _lock:
        _path=Path(root)/"providers.dpapi";_values={}
        if _path.exists():
            if _path.stat().st_size>65536:raise ValueError("Vault excede tamaño permitido")
            data=json.loads(transform(_path.read_bytes(),False).decode("utf-8"))
            if not isinstance(data,dict) or any(k not in KEYS or not isinstance(v,str) or len(v)>4096 for k,v in data.items()):raise ValueError("Vault inválido")
            _values=data
def get(key,default=None):
    with _lock:return _values.get(key,os.environ.get(key,default))
def set_value(key,value):
    global _values
    if key not in KEYS or not isinstance(value,str) or len(value)>4096:raise ValueError("Credencial inválida")
    with _lock:
        if _path is None:raise RuntimeError("Vault no inicializado")
        if _path.exists() and not _values:
            # Do not overwrite a vault that failed to decrypt.
            current=json.loads(transform(_path.read_bytes(),False).decode("utf-8"))
            if current:raise RuntimeError("Vuelve a abrir el vault antes de cambiar credenciales")
        new=dict(_values)
        if value:new[key]=value
        else:new.pop(key,None)
        encrypted=transform(json.dumps(new,ensure_ascii=False).encode(),True)
        fd,name=tempfile.mkstemp(dir=_path.parent)
        try:
            with os.fdopen(fd,"wb") as f:f.write(encrypted);f.flush();os.fsync(f.fileno())
            os.replace(name,_path);_values=new
        finally:
            if os.path.exists(name):os.unlink(name)
