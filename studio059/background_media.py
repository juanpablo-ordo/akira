"""Import explicitly selected local visual resources. Never executes files or opens URLs."""
from pathlib import Path
import hashlib,os,tempfile,re
SUFFIXES={".png",".jpg",".jpeg",".webp",".bmp",".gif",".mp4",".mov",".webm",".mkv"}
MAX_BYTES=96*1024*1024
def valid_name(name):
    return isinstance(name,str) and re.fullmatch(r"[a-f0-9]{64}\.(png|jpg|jpeg|webp|bmp|gif|mp4|mov|webm|mkv)",name) is not None
def resolve_media(root,name):
    if not valid_name(name):return None
    directory=Path(root)/"backgrounds";p=directory/name
    if p.is_symlink() or not p.is_file() or p.stat().st_size>MAX_BYTES:return None
    return p
def import_media(root,source):
    src=Path(source)
    suffix=src.suffix.lower()
    if suffix not in SUFFIXES or not src.is_file() or not 0<src.stat().st_size<=MAX_BYTES:raise ValueError("Formato no admitido o archivo mayor de 96 MiB.")
    directory=Path(root)/"backgrounds";directory.mkdir(parents=True,exist_ok=True)
    if directory.is_symlink():raise ValueError("Carpeta de fondos no válida.")
    h=hashlib.sha256();size=0
    fd,temp=tempfile.mkstemp(dir=directory,suffix=".partial")
    try:
        with os.fdopen(fd,"wb") as out,src.open("rb") as inp:
            while chunk:=inp.read(1024*1024):
                size+=len(chunk)
                if size>MAX_BYTES:raise ValueError("Archivo demasiado grande.")
                h.update(chunk);out.write(chunk)
        if not size:raise ValueError("Archivo vacío.")
        name=h.hexdigest()+suffix;target=directory/name
        if not target.exists():
            if len(list(directory.glob("*.*")))>32:raise ValueError("Biblioteca de fondos llena. Elimina fondos no utilizados.")
            os.replace(temp,target)
        return name
    finally:
        if os.path.exists(temp):os.unlink(temp)

