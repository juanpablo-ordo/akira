"""Strict neural review contract, bound to the proposal and observed evidence."""
import json,time
from .core import Review
from .assistant import local_chat
def decode(raw,p,evidence,now):
    d=json.loads(raw)
    if not isinstance(d,dict) or set(d)!={"proposal_id","symbol","revision","verdict","valid_until","evidence_ids"}:
        raise ValueError("Esquema de revisión incorrecto")
    if type(d["revision"]) is not int or type(d["valid_until"]) not in (float,int) or not isinstance(d["evidence_ids"],list) or not all(isinstance(x,str) for x in d["evidence_ids"]):
        raise ValueError("Tipos incorrectos")
    r=Review(d["proposal_id"],d["symbol"],d["revision"],d["verdict"],d["valid_until"],tuple(d["evidence_ids"]))
    if not r.valid(p,now,evidence):raise ValueError("No aprobada o revisión vencida/inconsistente")
    return r
def request_review(p,model,evidence):
    now=time.time()
    q="Evalúa la hipótesis con evidencia. Si no es suficiente rechaza. Devuelve solo JSON exacto sin markdown con proposal_id,symbol,revision,verdict (approve/reject/insufficient_data),valid_until (epoch <= "+str(min(p.expires,now+120))+"),evidence_ids (lista de IDs presentes). No inventes datos."
    raw=local_chat(q,{"proposal":vars(p),"evidence":evidence,"now":now},model)
    return decode(raw,p,evidence,time.time())
