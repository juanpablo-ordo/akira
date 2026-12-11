"""User-initiated optional upstream model download. No old application resources copied."""
import hashlib,os,shutil,urllib.request,tempfile
from pathlib import Path
NAME="gemma-4-E2B-it-Q4_K_M.gguf"
SIZE=3106738272
SHA="740185b21d22ceb83a11c3aa62ad5842ef32c70f6096d756bbee85a1e4ec34b8"
URL="https://huggingface.co/unsloth/gemma-4-E2B-it-GGUF/resolve/0314792d7f1f7e229411f620751375812bb9faf2/"+NAME
def verify(path):
    if not path.is_file() or path.stat().st_size!=SIZE:return False
    h=hashlib.sha256()
    with path.open("rb") as f:
        while b:=f.read(1024*1024):h.update(b)
    return h.hexdigest()==SHA
def download_gemma(root):
    root=Path(root)/"models";root.mkdir(parents=True,exist_ok=True)
    dest=root/NAME
    if verify(dest):return {"path":str(dest),"status":"VERIFIED","size":SIZE}
    if dest.exists():raise ValueError("Ya existe un archivo con hash distinto; no será sobrescrito")
    if shutil.disk_usage(root).free<SIZE+500_000_000:raise RuntimeError("Espacio insuficiente para Gemma")
    fd,tmp=tempfile.mkstemp(prefix="gemma-",suffix=".partial",dir=root)
    try:
        count=0;h=hashlib.sha256()
        with os.fdopen(fd,"wb") as f,urllib.request.urlopen(urllib.request.Request(URL,headers={"User-Agent":"AKIRA-model-download"}),timeout=60) as r:
            while b:=r.read(1024*1024):
                count+=len(b)
                if count>SIZE:raise ValueError("Tamaño inesperado")
                h.update(b);f.write(b)
            f.flush();os.fsync(f.fileno())
        if count!=SIZE or h.hexdigest()!=SHA:raise ValueError("Gemma no coincide con el archivo fijado")
        if dest.exists():raise ValueError("Destino ya existente")
        os.rename(tmp,dest)
        return {"path":str(dest),"status":"VERIFIED","size":count}
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

