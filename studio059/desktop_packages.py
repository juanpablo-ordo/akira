"""User-selected wheel installation in a separate Python venv, never into AKIRA or MT5."""
import os,subprocess,hashlib
from pathlib import Path
def install_wheel(root,python,wheel):
    py=Path(python).resolve();w=Path(wheel).resolve()
    if not py.is_file() or py.name.lower() not in ("python.exe","python3.exe"):raise ValueError("Selecciona Python instalado de confianza")
    if not w.is_file() or w.suffix.lower()!=".whl" or w.stat().st_size>200*1024**2:raise ValueError("Wheel no disponible o demasiado grande")
    env=Path(root)/"user-python";flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
    def run(args,timeout):
        r=subprocess.run(args,capture_output=True,text=True,timeout=timeout,creationflags=flags)
        if r.returncode:raise RuntimeError("Python/pip terminó con código "+str(r.returncode)+"; no se modificó el entorno de AKIRA")
    if not (env/"Scripts"/"python.exe").is_file():run([str(py),"-I","-m","venv",str(env)],180)
    run([str(env/"Scripts"/"python.exe"),"-I","-m","pip","--isolated","install","--no-index","--no-deps",str(w)],180)
    return "Wheel instalado en entorno separado: "+w.name

