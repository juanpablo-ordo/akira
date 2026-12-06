"""Persistent local conversations, explicit reset, bounded context; no cross-session replies."""
from pathlib import Path
import json,os,tempfile
from uuid import uuid4
class Conversations:
    def __init__(self,root):
        self.path=Path(root)/"chat-v1.json";self.id=uuid4().hex;self.turns=[]
        if self.path.exists():
            data=json.loads(self.path.read_text(encoding="utf-8"))
            if data.get("schema")!=1:raise ValueError("Esquema de conversación desconocido")
            self.id=str(data["id"]);self.turns=[(r,t) for r,t in data["turns"] if r in ("user","assistant") and isinstance(t,str)][-100:]
    def append(self,session,q,a):
        if session!=self.id:return False
        self.turns.extend([("user",q[:4000]),("assistant",a[:12000])]);self.turns=self.turns[-100:];self.save();return True
    def reset(self):
        self.id=uuid4().hex;self.turns=[];self.save()
    def save(self):
        fd,name=tempfile.mkstemp(dir=self.path.parent)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f:
                json.dump({"schema":1,"id":self.id,"turns":self.turns},f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
            os.replace(name,self.path)
        finally:
            if os.path.exists(name):os.unlink(name)
