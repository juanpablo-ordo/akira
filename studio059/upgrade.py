"""User-approved upgrade staging. No legacy installer is auto-run.
Signed cleanroom lineage, SHA256 and Windows Authenticode all required.
"""
import hashlib,json,os,re,shutil,sqlite3,subprocess,tempfile,time
from contextlib import closing
from pathlib import Path
from .channel import check,download,download_package,package_files
PRODUCT="AKIRA.CleanRoom.Preview"

def file_digest(path):
    h=hashlib.sha256();size=0
    with open(path,"rb") as f:
        while b:=f.read(1024*1024):h.update(b);size+=len(b)
    return size,h.hexdigest()

def windows_signature(path,trust):
    if os.name!="nt":raise RuntimeError("Authenticode requiere Windows")
    expected=str(trust.get("certificate_sha256","")).lower()
    if not re.fullmatch("[0-9a-f]{64}",expected):raise ValueError("Huella del firmante no configurada")
    script=r"""
param([string]$Target)
$ErrorActionPreference='Stop'
$s=Get-AuthenticodeSignature -LiteralPath $Target
if($s.Status -ne 'Valid' -or !$s.SignerCertificate){throw 'Firma Authenticode no válida'}
$hash=[System.Security.Cryptography.SHA256]::Create()
try{$h=([BitConverter]::ToString($hash.ComputeHash($s.SignerCertificate.RawData))).Replace('-','').ToLowerInvariant()}
finally{$hash.Dispose()}
[Console]::WriteLine($h)
"""
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"verify.ps1";p.write_text(script,encoding="utf-8-sig")
        result=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-File",str(p),str(Path(path).resolve())],capture_output=True,text=True,timeout=30,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if result.returncode or result.stdout.strip().lower()!=expected:raise RuntimeError("Firma o certificado del instalador no coincide")
    return True

def validate(path,trust_path,current):
    signed=check(trust_path,current)
    if signed.get("status")!="SIGNED_UPDATE_AVAILABLE" or signed.get("product")!=PRODUCT:
        raise ValueError("No existe una actualización firmada compatible con Cleanroom")
    trust=json.loads(Path(trust_path).read_text(encoding="utf-8"))
    size,digest=file_digest(path)
    if size!=signed["size"] or digest!=signed["sha256"]:raise ValueError("Instalador no coincide con manifiesto vigente")
    if signed.get("files"):
        rows,main=package_files(signed)
        if Path(path).name!=main["name"]:raise ValueError("Nombre del instalador no coincide")
        for row in rows:
            if file_digest(Path(path).parent/row["name"])!=(row["size"],row["sha256"]):raise ValueError("Archivo de paquete alterado")
    windows_signature(path,trust)
    return signed

def stage(store,trust_path,current):
    signed=check(trust_path,current)
    if signed.get("status")!="SIGNED_UPDATE_AVAILABLE" or signed.get("product")!=PRODUCT:
        raise ValueError("Canal sin instalador Cleanroom posterior firmado")
    directory=Path(tempfile.mkdtemp(prefix="upgrade-",dir=store.root))
    try:
        if signed.get("files"):installer=download_package(trust_path,current,directory,signed)
        else:
            installer=directory/"setup.exe"
            download(trust_path,current,installer)
        data=validate(installer,trust_path,current)
        return {"path":str(installer),"version":data["version"],"sha256":data["sha256"]}
    except Exception:
        shutil.rmtree(directory,ignore_errors=True);raise

def backup(store):
    root=Path(tempfile.mkdtemp(prefix="backup-",dir=store.root))
    with store.lock:
        for name in ("settings.json","chat-v1.json","providers.dpapi","gestures-v1.json","agenda-v1.json"):
            p=store.root/name
            if p.is_file():shutil.copy2(p,root/name)
        with closing(sqlite3.connect(store.db)) as source,closing(sqlite3.connect(root/"events.sqlite")) as target:
            source.backup(target)
    return root

def launch_verified(path,trust_path,current,store):
    # Verify again immediately before launch; UI has stopped new broker entries.
    signed=validate(path,trust_path,current)
    destination=backup(store)
    subprocess.Popen([str(Path(path).resolve())],shell=False,cwd=str(Path(path).parent))
    return {"version":signed["version"],"backup":str(destination)}

