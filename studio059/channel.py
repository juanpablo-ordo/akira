"""Read-only signed stable channel integration; no installation or execution."""
import base64,json,re,hashlib,os
from pathlib import Path
from datetime import datetime,timezone
from urllib.parse import urlsplit
from urllib.request import build_opener,HTTPRedirectHandler,Request
from .update_verify import canonical,version
def unique(pairs):
    data={}
    for k,v in pairs:
        if k in data:raise ValueError("Campo duplicado")
        data[k]=v
    return data
def trusted(url,origins):
    p=urlsplit(url)
    if p.scheme!="https" or p.username or p.password or p.port not in (443,None) or not p.hostname:
        raise ValueError("Origen no autorizado")
    if any(x in (".","..") for x in p.path.split("/")) or re.search(r'%2e|%2f|%5c|\\',p.path,re.I):raise ValueError("Ruta no autorizada")
    if not any(p.hostname==h and p.path.startswith(prefix) for h,prefix in origins):raise ValueError("Origen fuera del canal")
    return url
class Redirects(HTTPRedirectHandler):
    def __init__(self,origins):self.origins=origins
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        trusted(newurl,self.origins)
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def check(path,current):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    trust=json.loads(Path(path).read_text(encoding="utf-8"),object_pairs_hook=unique)
    origins=trust["origins"];key=base64.b64decode(trust["public_key"],validate=True)
    if len(key)!=32 or not origins or any(len(x)!=2 or not x[1].startswith("/") for x in origins):raise ValueError("Identidad inválida")
    url=trusted(trust["manifest_url"],origins)
    with build_opener(Redirects(origins)).open(Request(url,headers={"Accept":"application/json"}),timeout=15) as r:raw=r.read(65537)
    if len(raw)>65536:raise ValueError("Manifiesto demasiado grande")
    envelope=json.loads(raw,object_pairs_hook=unique);d=envelope["release"]
    Ed25519PublicKey.from_public_bytes(key).verify(base64.b64decode(envelope["signature"],validate=True),canonical(d))
    published=datetime.fromisoformat(d["published_utc"].replace("Z","+00:00"));expires=datetime.fromisoformat(d["expires_utc"].replace("Z","+00:00"))
    if not published.tzinfo or not expires.tzinfo or not published<=datetime.now(timezone.utc)<expires:raise ValueError("Manifiesto no vigente")
    if d["channel"]!="stable" or d["architecture"]!="windows-x64" or not re.fullmatch("[0-9a-f]{40}",d["commit"]) or not re.fullmatch("[0-9a-f]{64}",d["sha256"]):
        raise ValueError("Manifiesto inválido")
    trusted(d["url"],origins)
    if type(d["size"]) is not int or not 0<d["size"]<=12*1024**3:raise ValueError("Tamaño inválido")
    if version(d["minimum_version"])>version(current):return {"status":"INTERMEDIATE_REQUIRED","version":d["version"]}
    if version(d["version"])<=version(current):return {"status":"NO_NEWER_STABLE","version":d["version"]}
    return {"files":d.get("files",[]),"status":"SIGNED_UPDATE_AVAILABLE","version":d["version"],"notes":d.get("notes",""),"url":d["url"],"sha256":d["sha256"],"size":d["size"],"parts":d.get("parts",[]),"product":d.get("product") }

def download(path,current,target):
    """Re-fetch and verify manifest; stage bytes only, never execute an old installer."""
    data=check(path,current)
    if data["status"]!="SIGNED_UPDATE_AVAILABLE":return data
    trust=json.loads(Path(path).read_text(encoding="utf-8"),object_pairs_hook=unique)
    origins=trust["origins"];opener=build_opener(Redirects(origins))
    if data.get("files"):raise ValueError("Paquete EXE/BIN: usa Preparar actualización Cleanroom para preservar todos los archivos")
    dest=Path(target);temp=dest.with_suffix(dest.suffix+".partial")
    full=hashlib.sha256();total=0
    parts=data["parts"] or [{"url":data["url"],"size":data["size"],"sha256":data["sha256"]}]
    if len(parts)>24 or sum(p["size"] for p in parts)!=data["size"]:raise ValueError("Partes no válidas")
    try:
        with temp.open("xb") as f:
            for part in parts:
                if type(part["size"]) is not int or part["size"]<=0 or not re.fullmatch("[0-9a-f]{64}",part["sha256"]):raise ValueError("Parte inválida")
                h=hashlib.sha256();count=0
                with opener.open(Request(trusted(part["url"],origins)),timeout=30) as r:
                    while b:=r.read(1024*1024):
                        count+=len(b);total+=len(b)
                        if count>part["size"] or total>data["size"]:raise ValueError("Exceso de tamaño")
                        h.update(b);full.update(b);f.write(b)
                if count!=part["size"] or h.hexdigest()!=part["sha256"]:raise ValueError("Parte alterada")
            f.flush();os.fsync(f.fileno())
        if total!=data["size"] or full.hexdigest()!=data["sha256"]:raise ValueError("Instalador alterado")
        if dest.exists():raise ValueError("El destino ya existe")
        temp.rename(dest)
        return {"status":"SIGNED_DOWNLOAD_VERIFIED","path":str(dest),"version":data["version"],"note":"No ejecutado; comprobar compatibilidad con Cleanroom y firma Authenticode."}
    finally:
        if temp.exists():temp.unlink()

def package_files(data):
    """Named Inno Setup files, NOT byte chunks; each file covered by signed manifest."""
    rows=data.get("files",[])
    if not isinstance(rows,list) or not 1<=len(rows)<=24:raise ValueError("Lista de archivos inválida")
    names=set();total=0;exe=[]
    for r in rows:
        name=r["name"]
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,120}\.(exe|bin)",name,re.I) or ".." in name:
            raise ValueError("Nombre de archivo inválido")
        if name.casefold() in names:raise ValueError("Nombre duplicado")
        names.add(name.casefold())
        if type(r["size"]) is not int or r["size"]<=0 or not re.fullmatch("[0-9a-f]{64}",r["sha256"]):raise ValueError("Archivo inválido")
        total+=r["size"]
        if name.lower().endswith(".exe"):exe.append(r)
    if total>12*1024**3 or len(exe)!=1:raise ValueError("Paquete inválido")
    main=exe[0]
    if main["sha256"]!=data["sha256"] or main["size"]!=data["size"] or main["url"]!=data["url"]:raise ValueError("EXE no coincide con manifiesto")
    stem=Path(main["name"]).stem
    bins=[r["name"] for r in rows if r is not main]
    if any(not re.fullmatch(re.escape(stem)+r"-\d+\.bin",name,re.I) for name in bins):raise ValueError("BIN no coincide con instalador")
    if bins and {int(Path(n).stem.rsplit("-",1)[1]) for n in bins}!=set(range(1,len(bins)+1)):raise ValueError("Segmentos incompletos")
    return rows,main

def download_package(path,current,directory,data=None):
    data=data or check(path,current)
    if data["status"]!="SIGNED_UPDATE_AVAILABLE":raise ValueError("No hay actualización disponible")
    rows,main=package_files(data)
    trust=json.loads(Path(path).read_text(encoding="utf-8"),object_pairs_hook=unique)
    origins=trust["origins"];opener=build_opener(Redirects(origins))
    directory=Path(directory)
    for r in rows:
        dest=directory/r["name"];tmp=dest.with_suffix(dest.suffix+".partial")
        if dest.exists():raise ValueError("Destino existente")
        h=hashlib.sha256();count=0
        try:
            with tmp.open("xb") as f,opener.open(Request(trusted(r["url"],origins)),timeout=30) as source:
                while b:=source.read(1024*1024):
                    count+=len(b)
                    if count>r["size"]:raise ValueError("Archivo demasiado grande")
                    h.update(b);f.write(b)
                f.flush();os.fsync(f.fileno())
            if count!=r["size"] or h.hexdigest()!=r["sha256"]:raise ValueError("Integridad incorrecta")
            tmp.rename(dest)
        finally:tmp.unlink(missing_ok=True)
    return directory/main["name"]

