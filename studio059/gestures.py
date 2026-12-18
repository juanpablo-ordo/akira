"""Declarative, bounded procedural animation. No executable model output or trading access."""
from dataclasses import dataclass,asdict
from pathlib import Path
from math import isfinite,sin,pi
import json,os,tempfile,hashlib,random,time
CHANNELS={"smile":(-1.,1.),"eye":(.08,1.3),"tilt":(-.23,.23),"bounce":(-.14,.14),"energy":(.0,1.),"spread":(.8,1.18),"mouth":(0.,1.)}
NEUTRAL={"smile":.45,"eye":.84,"tilt":0.,"bounce":0.,"energy":.4,"spread":1.,"mouth":.08}
CONTEXTS={
 "En espera":{"smile":.7,"eye":.65,"energy":.32},
 "Escuchando":{"smile":.22,"eye":1.12,"tilt":.10,"energy":.52},
 "Pensando":{"smile":.05,"eye":.45,"tilt":-.13,"energy":.72},
 "Hablando":{"smile":.65,"eye":.7,"mouth":.5,"energy":.65},
 "Analizando":{"smile":.15,"eye":.55,"energy":.85,"spread":1.08},
 "Error":{"smile":-.58,"eye":1.18,"energy":.82,"spread":.92},
 "Confirmado":{"smile":.95,"eye":.38,"bounce":.12,"energy":.92},
 "Descartado":{"smile":-.22,"eye":.6,"tilt":-.08,"energy":.4},
}
@dataclass(frozen=True)
class Gesture:
    name:str
    context:str
    duration:float
    frames:tuple
    def sample(self,t):
        x=max(0.,min(1.,t/self.duration))
        for a,b in zip(self.frames,self.frames[1:]):
            if x<=b[0]:
                f=(x-a[0])/(b[0]-a[0]);f=f*f*(3-2*f)
                return {k:a[1][k]+(b[1][k]-a[1][k])*f for k in CHANNELS}
        return dict(self.frames[-1][1])
def validate(raw):
    if not isinstance(raw,dict) or set(raw)!={"name","context","duration","frames"}:raise ValueError("Esquema de gesto inválido")
    name=raw["name"];context=raw["context"];duration=raw["duration"]
    if not isinstance(name,str) or not 1<=len(name)<=48 or context not in CONTEXTS:raise ValueError("Identidad de gesto inválida")
    if type(duration) not in (int,float) or not isfinite(duration) or not .4<=duration<=5:raise ValueError("Duración inválida")
    frames=raw["frames"]
    if not isinstance(frames,(list,tuple)) or not 2<=len(frames)<=12:raise ValueError("Fotogramas inválidos")
    result=[];last=-1.
    for pair in frames:
        if not isinstance(pair,(list,tuple)) or len(pair)!=2:raise ValueError("Fotograma inválido")
        t,values=pair
        if type(t) not in (float,int) or not isfinite(t) or not last<t<=1 or not isinstance(values,dict) or set(values)!=set(CHANNELS):raise ValueError("Canales inválidos")
        for k,(lo,hi) in CHANNELS.items():
            v=values[k]
            if type(v) not in (int,float) or not isfinite(v) or not lo<=v<=hi:raise ValueError("Canal fuera de rango")
        result.append((float(t),dict(values)));last=t
    if result[0][0]!=0 or result[-1][0]!=1:raise ValueError("Extremos de gesto inválidos")
    return Gesture(name,context,float(duration),tuple(result))
def pose(context):
    return {**NEUTRAL,**CONTEXTS.get(context,{})}
def compose(context,variant=0):
    if context not in CONTEXTS:context="En espera"
    rng=random.Random(context+":"+str(variant));base=pose(context)
    peak={k:max(lo,min(hi,base[k]+rng.uniform(-.09,.09)*(hi-lo))) for k,(lo,hi) in CHANNELS.items()}
    peak["bounce"]=max(-.14,min(.14,base["bounce"]+rng.uniform(.015,.06)))
    return validate({"name":context+" "+str(variant+1),"context":context,"duration":round(rng.uniform(1.0,2.5),2),"frames":[(0,base),(.32,peak),(.75,base),(1,base)]})
def identity(g):
    return hashlib.sha256(json.dumps([g.context,g.duration,g.frames],sort_keys=True,separators=(",",":")).encode()).hexdigest()[:20]
class GestureLibrary:
    LIMIT=96
    def __init__(self,root):
        self.path=Path(root)/"gestures-v1.json";self.rows={};self.error="";self.reused=0
        try:
            if self.path.exists():
                if self.path.stat().st_size>1_000_000:raise ValueError("Biblioteca demasiado grande")
                raw=json.loads(self.path.read_text(encoding="utf-8"))
                if raw.get("schema")!=1 or not isinstance(raw.get("gestures"),list):raise ValueError("Esquema desconocido")
                for row in raw["gestures"][-self.LIMIT:]:
                    g=validate(row);self.rows[identity(g)]=g
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            self.rows={};self.error="Biblioteca dañada; no se sobrescribe automáticamente."
    def write(self):
        if self.error:return
        self.path.parent.mkdir(parents=True,exist_ok=True);fd,tmp=tempfile.mkstemp(dir=self.path.parent)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f:
                json.dump({"schema":1,"gestures":[asdict(g) for g in self.rows.values()]},f,ensure_ascii=False,allow_nan=False);f.flush();os.fsync(f.fileno())
            os.replace(tmp,self.path)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    def remember(self,g):
        g=validate(asdict(g));key=identity(g)
        if key in self.rows:self.reused+=1;return self.rows[key]
        if len(self.rows)>=self.LIMIT:self.rows.pop(next(iter(self.rows)))
        self.rows[key]=g
        try:self.write()
        except OSError:self.error="No se pudo guardar la biblioteca; se conserva en memoria."
        return g
    def choose(self,context,variant=0,learn=True):
        candidates=[g for g in self.rows.values() if g.context==context]
        # Grow a small repertoire per context, then reuse indefinitely.
        target=4
        if candidates and (not learn or len(candidates)>=target):
            self.reused+=1;return candidates[variant%len(candidates)]
        if not learn:return compose(context,0)
        return self.remember(compose(context,len(candidates)))
    def clear(self):
        self.rows.clear();self.error="";self.reused=0;self.write()
class Motion:
    def __init__(self,library=None):
        self.library=library;self.state="En espera";self.values=pose(self.state);self.target=pose(self.state)
        self.active=[];self.manual=False;self.variant=0;self.last=time.monotonic();self.last_gesture=0.;self.phase=0.;self.autonomous=True;self.learn=True;self.intensity=.8;self.speed=1.;self.level=0.
    def play(self,gesture,now=None):
        now=time.monotonic() if now is None else now
        self.state=gesture.context;self.target=pose(gesture.context)
        self.active=[(now,gesture)];self.manual=True;self.last_gesture=now
    def trigger(self,context,now=None):
        if context not in CONTEXTS: return
        now=time.monotonic() if now is None else now
        if self.library:g=self.library.choose(context,self.variant,self.learn)
        else:g=compose(context,self.variant%4)
        self.variant+=1;self.active=(self.active+[(now,g)])[-2:];self.last_gesture=now
    def set_state(self,state):
        if state not in CONTEXTS:state="En espera"
        if self.state!=state:
            self.state=state;self.target=pose(state);self.active=[];self.manual=False
            if self.autonomous:self.trigger(state)
    def step(self,now=None):
        now=time.monotonic() if now is None else now
        dt=max(0.,min(.1,now-self.last));self.last=now;self.phase=(self.phase+dt*self.speed) % 1000
        if self.autonomous and not self.manual and now-self.last_gesture>5/self.speed:self.trigger(self.state,now)
        self.active=[(t,g) for t,g in self.active if (now-t)*self.speed<g.duration]
        if not self.active:self.manual=False
        target=dict(self.target)
        if self.autonomous or self.manual:
            for t,g in self.active:
                elapsed=max(0.,(now-t)*self.speed);weight=sin(pi*min(1,elapsed/g.duration))*.75*self.intensity
                v=g.sample(elapsed);base=pose(g.context)
                for k in target:target[k]+=weight*(v[k]-base[k])
        for k,(lo,hi) in CHANNELS.items():
            v=max(lo,min(hi,target[k]));self.values[k]+=(v-self.values[k])*min(1,dt*8)
        return dict(self.values)
