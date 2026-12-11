"""Fresh, atomic user configuration and event journal."""
from contextlib import closing
from pathlib import Path
import json, os, sqlite3, tempfile, threading, time
from .core import Profile, SYMBOLS, Core

class Store:
    def __init__(self, root):
        self.root=Path(root); self.root.mkdir(parents=True,exist_ok=True)
        self.path=self.root/"settings.json"; self.db=self.root/"events.sqlite"
        self.lock=threading.RLock()
        with closing(sqlite3.connect(self.db)) as c, c:
            c.execute("CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, stamp REAL, kind TEXT, payload TEXT)")
    def load(self):
        if not self.path.exists(): return Core(), {}
        raw=json.loads(self.path.read_text(encoding="utf-8"))
        if raw.get("schema") != 1: raise ValueError("Esquema desconocido; no se ha sobrescrito")
        profiles={s:Profile(**raw["profiles"][s]) for s in SYMBOLS}
        return Core(profiles, raw["global_limit"],raw.get("daily_limit")), raw.get("options",{})
    def save(self, core, options):
        data=core.snapshot()
        payload={"schema":1,"profiles":data["profiles"],"global_limit":data["global_limit"],"daily_limit":data["daily_limit"],"options":options}
        with self.lock:
            fd,tmp=tempfile.mkstemp(dir=self.root)
            try:
                with os.fdopen(fd,"w",encoding="utf-8") as f:
                    json.dump(payload,f,ensure_ascii=False,indent=2,allow_nan=False); f.flush(); os.fsync(f.fileno())
                os.replace(tmp,self.path)
            finally:
                if os.path.exists(tmp): os.unlink(tmp)
    def event(self,kind,payload):
        with self.lock, closing(sqlite3.connect(self.db)) as c, c:
            c.execute("INSERT INTO events(stamp,kind,payload) VALUES(?,?,?)",(time.time(),kind,json.dumps(payload,ensure_ascii=False,allow_nan=False)))
    def record_batch(self, entries):
        """One transaction for the terminal events produced together by a cycle."""
        with self.lock, closing(sqlite3.connect(self.db)) as c, c:
            c.executemany("INSERT INTO events(stamp,kind,payload) VALUES(?,?,?)",
                          [(stamp,kind,json.dumps(payload,ensure_ascii=False,allow_nan=False))
                           for stamp,kind,payload in entries])

    def history(self, limit=500):
        with self.lock,closing(sqlite3.connect(self.db)) as c, c:
            rows=c.execute("SELECT stamp,kind,payload FROM events ORDER BY id DESC LIMIT ?",(max(1,min(limit,10000)),)).fetchall()
        return [{"time":t,"kind":k,"payload":json.loads(p)} for t,k,p in rows]

    def events_of(self,kinds):
        if not kinds:return []
        with self.lock,closing(sqlite3.connect(self.db)) as c,c:
            rows=c.execute("SELECT stamp,kind,payload FROM events WHERE kind IN ("+",".join("?" for _ in kinds)+") ORDER BY id",tuple(kinds)).fetchall()
        return [{"time":t,"kind":k,"payload":json.loads(p)} for t,k,p in rows]

