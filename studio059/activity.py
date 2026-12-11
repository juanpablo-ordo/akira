"""Observable engine events and read-only market hypotheses; never a broker gateway."""
import time
from .multi_frame import multi_ranked
from .core import SYMBOLS
from .diagnostics_ui import explain
def preview(snapshot,profiles,now=None):
    now=time.time() if now is None else now
    if not snapshot or not 0<=now-snapshot.get("time",0)<=30:return [{"code":"STALE_SNAPSHOT","mode":"READ_ONLY"}]
    rows=[]
    for symbol in SYMBOLS:
        p,rev=profiles[symbol];data=snapshot.get("symbols",{}).get(symbol,{})
        if not p.enabled:rows.append({"symbol":symbol,"code":"SYMBOL_DISABLED","mode":"READ_ONLY"});continue
        if not now-10<=data.get("tick_time",0)<=now+2:
            rows.append({"symbol":symbol,"code":"QUOTE_STALE_OR_SESSION_CLOSED","mode":"READ_ONLY"});continue
        choices,diag=multi_ranked(symbol,p,rev,data,now)
        rows.append({"symbol":symbol,"mode":"READ_ONLY","code":"PREVIEW","diagnostics":diag,"candidates":[{"rank":i+1,"frame":x.proposal.frame,"kind":x.proposal.kind,"side":x.proposal.side,"entry":x.proposal.entry,"stop":x.proposal.stop,"target":x.proposal.target,"score":round(x.score,2)} for i,x in enumerate(choices[:10])],"note":"Hipótesis sin revisión IA, cálculo final de riesgo ni envío al broker."})
    return rows
def format_event(row):
    prefix=" · ".join(str(row[k]) for k in ("symbol","frame") if row.get(k))
    stage=row.get("stage")
    text={
        "START":"AKIRA iniciada. Esperando la primera lectura de MT5.",
        "READ":"Lectura de MT5 · "+str(row.get("message","")),
        "CYCLE_START":"Iniciando ciclo de análisis",
        "FRAME_START":"Analizando velas cerradas",
        "FRAME_RESULT":explain(row),
        "RESEARCH_USED":"Fuentes vigentes incorporadas: "+(", ".join(row.get("sources",[])) or "ninguna disponible"),
        "RANKED":"Comparación de temporalidades terminada",
        "AI_REVIEW":"Solicitando revisión al modelo local",
        "AI_RESULT":explain(row),
        "GATEWAY_CHECK":"Validando riesgo, margen, cotización y autorización",
        "GATEWAY_RESULT":explain(row),
        "SKIP":explain(row),
        "CYCLE_END":"Ciclo finalizado",
        "REVIEW":"Revisión de solo lectura · "+str(row.get("message","")),
        "SOURCE":"Fuente "+str(row.get("source",""))+" · "+str(row.get("status",""))+(" · consulta en curso" if row.get("fetching") else ""),
    }.get(stage,str(stage))
    if "count" in row:text+=" · "+str(row["count"])+" candidatas"
    if stage=="CYCLE_START":text+=" · "+", ".join(row.get("frames",[]))
    if stage=="AI_REVIEW":text+=f" · {'BUY' if row['side']==1 else 'SELL'} {row['kind']} | entrada {row['entry']:.2f} | SL {row['stop']:.2f} | TP {row['target']:.2f}"
    if stage=="RANKED":
        for i,c in enumerate(row.get("candidates",[]),1):
            text+=f"\n  {i}. {c['frame']} {'BUY' if c['side']==1 else 'SELL'} {c['kind']} | entrada {c['entry']:.2f} | SL {c['stop']:.2f} | TP {c['target']:.2f} | puntuación {c['score']}"
    return (prefix+" · " if prefix and stage not in ("FRAME_RESULT","AI_RESULT","GATEWAY_RESULT","SKIP") else "")+text

