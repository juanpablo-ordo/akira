"""Import only validated Cleanroom profile values; no journal, credentials or authorizations."""
import json
from pathlib import Path
from .core import Profile,Core,SYMBOLS
def read_profiles(path):
    p=Path(path)
    if not p.is_file() or p.stat().st_size>250000:raise ValueError("Archivo de configuración inválido")
    raw=json.loads(p.read_text(encoding="utf-8"))
    if raw.get("schema")!=1 or set(raw.get("profiles",{}))!=set(SYMBOLS):raise ValueError("Formato Cleanroom no compatible; no se importan datos ambiguos")
    profiles={s:Profile(**raw["profiles"][s]) for s in SYMBOLS}
    core=Core(profiles,raw["global_limit"],raw.get("daily_limit"))
    return core.snapshot()

