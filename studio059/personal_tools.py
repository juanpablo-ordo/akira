"""Explicit user commands only. No model output, trading access, or arbitrary code execution."""
import json,os,re,tempfile,time,unicodedata
from pathlib import Path
from datetime import datetime
from uuid import uuid4
from urllib.parse import urlsplit
from urllib.request import Request,build_opener,ProxyHandler
from .assistant import NoRedirect
from .credentials import get
COLORS={"rojo":[255,0,0],"azul":[0,80,255],"verde":[0,255,0],"morado":[148,0,211],"rosa":[255,40,150],"blanco":[255,255,255],"amarillo":[255,220,0]}
def plain(q):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD",q.casefold()) if not unicodedata.combining(c)).strip().split())
def intent(q):
    t=plain(q).strip(" .!?")
    m=re.fullmatch(r"(?:abre|abrir|abreme) (?:la |el )?(calculadora|bloc de notas|explorador)",t)
    if m:return ("app",{"name":{"calculadora":"Calculadora","bloc de notas":"Bloc de notas","explorador":"Explorador"}[m[1]]})
    m=re.fullmatch(r"(?:enciende|prende|apaga|apagar|encender) (?:la |las )?luces?",t)
    if m:return ("light",{"action":"off" if t.startswith("apag") else "on"})
    m=re.fullmatch(r"(?:pon|cambia|ponme) (?:la |las )?luces? (?:en |de color |a )?(rojo|azul|verde|morado|rosa|blanco|amarillo)",t)
    if m:return ("light",{"action":"color","color":m[1]})
    if t in ("pausa la musica","pausa musica","reanuda la musica","reanuda musica","siguiente cancion","cancion anterior"):
        return ("media",{"action":"pause" if t.startswith("pausa") else "play" if t.startswith("reanuda") else "next" if t.startswith("siguiente") else "previous"})
    if t in ("que tengo en mi agenda","mi agenda","muestra mi agenda","ver recordatorios"):return ("agenda",{})
    return None
def endpoint(value):
    u=urlsplit(value.strip())
    if u.scheme not in ("http","https") or not u.hostname or u.username or u.password or u.path not in ("","/") or u.query or u.fragment:raise ValueError("Usa una URL base válida sin usuario ni ruta.")
    if u.scheme=="http" and u.hostname not in ("localhost","127.0.0.1","::1"):raise ValueError("Utiliza HTTPS para equipos de red. HTTP solo para localhost.")
    return value.strip().rstrip("/")
def entity(value,domain):
    if not re.fullmatch(domain+r"\.[a-z0-9_]{1,100}",value):raise ValueError("Identificador de dispositivo inválido: "+domain+".nombre")
    return value
class Home:
    def __init__(self,url,light,media,opener=None):
        self.url=endpoint(url);self.light=entity(light,"light") if light else "";self.media=entity(media,"media_player") if media else ""
        self.opener=opener or build_opener(ProxyHandler({}),NoRedirect())
    def request(self,path,body=None):
        key=get("AKIRA_HOME_TOKEN","")
        if not key:raise ValueError("Configura el token de Home Assistant en Sistema y privacidad.")
        headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"}
        req=Request(self.url+path,headers=headers,data=json.dumps(body).encode() if body is not None else None,method="POST" if body is not None else "GET")
        try:
            with self.opener.open(req,timeout=8) as r:
                raw=r.read(262145)
                if len(raw)>262144:raise ValueError("Respuesta demasiado grande")
                return json.loads(raw)
        except Exception as exc:raise RuntimeError("Home Assistant no confirmó la solicitud ("+type(exc).__name__+"). Comprueba conexión y permisos.") from None
    def status(self):
        result={}
        for domain,target in (("Luz",self.light),("Reproductor",self.media)):
            if target:result[domain]=self.request("/api/states/"+target).get("state","desconocido")
        if not result:raise ValueError("Configura por lo menos una entidad.")
        return result
    def execute(self,action,params):
        if action=="light":
            target=entity(self.light,"light");operation=params["action"]
            if operation not in ("on","off","color"):raise ValueError("Acción no autorizada")
            body={"entity_id":target}
            if operation=="color":body["rgb_color"]=COLORS[params["color"]]
            service="turn_off" if operation=="off" else "turn_on";domain="light"
        elif action=="media":
            target=entity(self.media,"media_player");domain="media_player";service={"play":"media_play","pause":"media_pause","next":"media_next_track","previous":"media_previous_track"}[params["action"]];body={"entity_id":target}
        else:raise ValueError("Acción no autorizada")
        self.request("/api/services/"+domain+"/"+service,body)
        # Read the resulting state; never claim the physical device changed without a report.
        state=self.request("/api/states/"+target).get("state","desconocido")
        return "Home Assistant recibió la solicitud. Estado informado por el dispositivo: "+str(state)
class Agenda:
    def __init__(self,root):
        self.path=Path(root)/"agenda-v1.json";self.rows=[];self.error=""
        if self.path.exists():
            try:
                if self.path.stat().st_size>500000:raise ValueError()
                data=json.loads(self.path.read_text(encoding="utf-8"))
                if data["schema"]!=1 or not isinstance(data["items"],list):raise ValueError()
                for x in data["items"][:200]:
                    if not isinstance(x["id"],str) or not isinstance(x["text"],str) or not isinstance(x["at"],(int,float)) or not isinstance(x["done"],bool):raise ValueError()
                    self.rows.append(x)
            except (OSError,ValueError,KeyError,TypeError):self.rows=[];self.error="Agenda dañada; se conserva el archivo original."
    def save(self):
        if self.error:raise ValueError(self.error)
        fd,tmp=tempfile.mkstemp(dir=self.path.parent)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump({"schema":1,"items":self.rows},f,ensure_ascii=False,allow_nan=False);f.flush();os.fsync(f.fileno())
            os.replace(tmp,self.path)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    def add(self,text,at):
        text=text.strip()
        if not 1<=len(text)<=200 or not time.time()-60<=at<=time.time()+366*86400 or len(self.rows)>=200:raise ValueError("Fecha o texto inválidos; límite de 200 recordatorios.")
        row={"id":uuid4().hex,"text":text,"at":float(at),"done":False};self.rows.append(row)
        try:self.save()
        except Exception:self.rows.pop();raise
        return row
    def due(self,now=None):
        now=time.time() if now is None else now
        return [x for x in self.rows if not x["done"] and x["at"]<=now]
    def dismiss(self,ident):
        row=next(x for x in self.rows if x["id"]==ident);old=row["done"];row["done"]=True
        try:self.save()
        except Exception:row["done"]=old;raise
    def delete(self,ident):
        i=next(i for i,x in enumerate(self.rows) if x["id"]==ident);row=self.rows.pop(i)
        try:self.save()
        except Exception:self.rows.insert(i,row);raise

