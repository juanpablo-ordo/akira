"""Compare explicitly saved, same-account, disjoint equal-duration realized-flow periods."""
import hashlib,json
from datetime import datetime
from math import isfinite
def scope(account):
    return hashlib.sha256(json.dumps(list(account),separators=(",",":")).encode()).hexdigest()
def snapshot(data,account,version):
    keys=("deals","net","commission","swap","fee","realized_flow_drawdown")
    return {"scope":scope(account),"version":version,"currency":data["currency"],"filter":data.get("filter","Todos"),"from_utc":data["from_utc"],"to_utc":data["to_utc"],"summary":{k:data["summary"][k] for k in keys}}
def compare(a,b):
    def stamp(x,k):return datetime.fromisoformat(x[k]).timestamp()
    if any(a.get(k)!=b.get(k) for k in ("scope","currency","filter")):return {"status":"NOT_COMPARABLE","reason":"Cuenta, moneda o filtro distinto"}
    af,at,bf,bt=stamp(a,"from_utc"),stamp(a,"to_utc"),stamp(b,"from_utc"),stamp(b,"to_utc")
    if min(at-af,bt-bf)<=0 or abs((at-af)-(bt-bf))>60 or max(af,bf)<min(at,bt):return {"status":"NOT_COMPARABLE","reason":"Periodos solapados o de distinta duración"}
    if af>bf:a,b=b,a
    delta={k:b["summary"][k]-v for k,v in a["summary"].items() if isinstance(v,(int,float)) and isfinite(v) and isinstance(b["summary"].get(k),(int,float)) and isfinite(b["summary"][k])}
    return {"status":"DESCRIPTIVE_ONLY","before":a["version"],"after":b["version"],"delta":delta,"note":"Flujos realizados, no comparación causal de estrategias ni beneficio garantizado."}

