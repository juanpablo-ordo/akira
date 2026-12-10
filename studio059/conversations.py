"""Local conversation library with trash, memory and session invalidation."""
from pathlib import Path
import json,os,tempfile,time
from uuid import uuid4
class Conversations:
    def __init__(self,root):
        self.path=Path(root)/"chat-v1.json";self.id=uuid4().hex;self.turns=[];self.archives={};self.trash={};self.memory=""
        if self.path.exists():
            data=json.loads(self.path.read_text(encoding="utf-8"))
            if data.get("schema") not in (1,2):raise ValueError("Esquema de conversación desconocido")
            self.id=str(data["id"]);self.turns=self._turns(data["turns"])
            self.archives=data.get("archives",{});self.trash=data.get("trash",{});self.memory=str(data.get("memory",""))[:4000]
    @staticmethod
    def _turns(rows):
        return [(r,t) for r,t in rows if r in ("user","assistant") and isinstance(t,str)][-100:]
    def append(self,session,q,a):
        if session!=self.id:return False
        self.turns.extend([("user",q[:4000]),("assistant",a[:12000])]);self.turns=self.turns[-100:];self.save();return True
    def _record(self):
        return {"title":next((t[:65] for r,t in self.turns if r=="user"),"Conversación"),"turns":list(self.turns),"stamp":time.time()}
    def _archive_current(self):
        if self.turns:self.archives[self.id]=self._record()
    def reset(self):
        self._archive_current();self.id=uuid4().hex;self.turns=[];self.save()
    def select(self,ident):
        if ident==self.id:return
        row=self.archives.pop(ident);self._archive_current()
        self.id=uuid4().hex;self.turns=self._turns(row["turns"]);self.save()
    def discard(self,ident):
        if ident==self.id:
            self.trash[ident]=self._record();self.id=uuid4().hex;self.turns=[]
        else:self.trash[ident]=self.archives.pop(ident)
        self.save()
    def restore(self,ident):
        self.archives[ident]=self.trash.pop(ident);self.save()
    def purge(self):
        self.trash.clear();self.save()
    def set_memory(self,value):
        self.memory=str(value)[:4000];self.save()
    def save(self):
        fd,name=tempfile.mkstemp(dir=self.path.parent)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f:
                json.dump({"schema":2,"id":self.id,"turns":self.turns,"archives":self.archives,"trash":self.trash,"memory":self.memory},f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
            os.replace(name,self.path)
        finally:
            if os.path.exists(name):os.unlink(name)

