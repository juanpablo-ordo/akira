"""Verify update metadata without applying or executing downloaded code."""
import base64, hashlib, json, time
from datetime import datetime
from urllib.parse import urlparse

def canonical(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf-8")

def version(v):
    a=v.split(".")
    if len(a)!=3 or any(not x.isdigit() for x in a): raise ValueError("Versión inválida")
    return tuple(map(int,a))
def verify(envelope,public_key,current,allowed_origin,now=None):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    d=envelope["release"]
    Ed25519PublicKey.from_public_bytes(public_key).verify(base64.b64decode(envelope["signature"],validate=True),canonical(d))
    if d["channel"]!="stable" or d["architecture"]!="windows-x64" or version(d["version"])<=version(current):
        raise ValueError("Canal, arquitectura o versión inválidos")
    if version(d["minimum_version"])>version(current): raise ValueError("Se requiere versión intermedia")
    expiry=datetime.fromisoformat(d["expires_utc"].replace("Z","+00:00"))
    if expiry.tzinfo is None or expiry.timestamp()<=(now if now is not None else time.time()):
        raise ValueError("Manifiesto vencido")
    u=urlparse(d["url"])
    if u.scheme!="https" or "https://"+u.netloc!=allowed_origin or u.username or u.password: raise ValueError("Origen no autorizado")
    digest=d["sha256"]
    if len(digest)!=64 or any(c not in "0123456789abcdef" for c in digest) or type(d["size"]) is not int or d["size"]<=0:
        raise ValueError("Integridad inválida")
    return d
def check_file(path,release):
    h=hashlib.sha256(); count=0
    with open(path,"rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): count+=len(b); h.update(b)
    return count==release["size"] and h.hexdigest()==release["sha256"]

