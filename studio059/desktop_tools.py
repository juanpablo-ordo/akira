"""Explicit desktop utilities. No shell or arbitrary executable from model output."""
import os,subprocess,sys,hashlib,hmac,secrets
from pathlib import Path
APP_NAMES={"Bloc de notas":"notepad.exe","Calculadora":"calc.exe","Explorador":"explorer.exe"}
def open_application(name):
    if os.name!="nt" or name not in APP_NAMES:raise ValueError("Aplicación no autorizada")
    exe=Path(os.environ.get("SystemRoot","C:/Windows"))/"System32"/APP_NAMES[name]
    if not exe.is_file():raise RuntimeError("Aplicación no disponible")
    subprocess.Popen([str(exe)],shell=False)
    return "Solicitud de apertura enviada: "+name
def pin_hash(pin,salt=None):
    if not isinstance(pin,str) or not pin.isascii() or not pin.isdigit() or not 6<=len(pin)<=12:raise ValueError("PIN de 6 a 12 dígitos")
    salt=bytes.fromhex(salt) if salt else secrets.token_bytes(16)
    return {"salt":salt.hex(),"digest":hashlib.pbkdf2_hmac("sha256",pin.encode(),salt,600000).hex()}
def verify_pin(pin,record):
    try:return hmac.compare_digest(pin_hash(pin,record["salt"])["digest"],record["digest"])
    except (ValueError,KeyError,TypeError):return False
def redact(value):
    private={"account_id","account","login","server","ticket","position_id","order","deal","api_key","key","password","token"}
    if isinstance(value,dict):return {k:("[oculto]" if k.casefold() in private else redact(v)) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [redact(x) for x in value]
    return value
def startup(enabled):
    if os.name!="nt" or not getattr(sys,"frozen",False):raise RuntimeError("Solo disponible en la aplicación instalada de Windows")
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
        if enabled:winreg.SetValueEx(k,"AKIRA-Cleanroom",0,winreg.REG_SZ,subprocess.list2cmdline([sys.executable]))
        else:
            try:winreg.DeleteValue(k,"AKIRA-Cleanroom")
            except FileNotFoundError:pass
    return bool(enabled)

