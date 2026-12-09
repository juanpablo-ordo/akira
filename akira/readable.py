"""Human-readable views. Structured records remain in the engine and journal."""
from datetime import datetime,timezone
from math import isfinite
from .diagnostics_ui import LABELS
NAMES={"account_mode":"Tipo de cuenta","balance":"Saldo","equity":"Patrimonio (saldo más resultado abierto)","margin":"Margen utilizado","margin_free":"Margen disponible","margin_level":"Nivel de margen (%)","currency":"Moneda","trade_allowed":"Negociación permitida","bid":"Precio de venta","ask":"Precio de compra","tick_time":"Hora de cotización","frame":"Temporalidad","entry":"Precio de entrada","stop":"Stop loss (límite de pérdida)","sl":"Stop loss","target":"Objetivo de beneficio","tp":"Take profit","risk":"Riesgo estimado","reward":"Beneficio estimado","score":"Puntuación técnica (no probabilidad)","side":"Dirección","kind":"Tipo de orden","code":"Resultado","status":"Estado","error":"Motivo","detail":"Detalle","note":"Nota","symbol":"Instrumento","time":"Hora","hora":"Hora","published":"Publicación","indexed_at":"Indexación","scheduled":"Hora del evento","fetched":"Hora de consulta","age_seconds":"Antigüedad (segundos)","ttl":"Vigencia máxima (segundos)","summary":"Resumen","title":"Título","url":"Enlace a la fuente","source":"Fuente","fetching":"Consulta en curso","assets":"Instrumentos","data":"Datos disponibles","positions":"Posiciones abiertas","orders":"Órdenes pendientes","volume":"Lotes","profit":"Resultado flotante","commission":"Comisión","swap":"Financiación","fee":"Otros cargos","net":"Resultado neto","reserved":"Riesgo reservado internamente","global_limit":"Límite de riesgo conjunto (USD)","daily_limit":"Límite diario (USD)","paused":"Entradas pausadas","risk_usd":"Riesgo máximo (USD)","min_rr":"Relación beneficio/riesgo mínima","min_net_goal":"Beneficio neto mínimo estimado","breakeven_r":"Activación de equilibrio (R)","trail_r":"Activación del seguimiento (R)","trail_atr":"Distancia del seguimiento (ATR)","ema21":"EMA 21 (media móvil exponencial)","ema50":"EMA 50 (media móvil exponencial)","sma20":"SMA 20 (media móvil simple)","rsi14":"RSI 14 (impulso relativo)","atr14":"ATR 14 (volatilidad)","adx14_simple":"ADX (fuerza de tendencia)","vwap20":"Precio medio ponderado por volumen","macd":"MACD (impulso/tendencia)","support20":"Soporte reciente","resistance20":"Resistencia reciente","volume_ratio":"Volumen relativo","bollinger_upper":"Banda superior de Bollinger","bollinger_lower":"Banda inferior de Bollinger","closed_at":"Cierre de vela","max_positions":"Máximo de posiciones potenciales","max_pending":"Máximo de pendientes","enabled":"Activado","account_id":"Identidad de cuenta","log_tail":"Registro técnico del motor","args":"Parámetros del motor","logical_cpu":"Procesadores lógicos","ram_gib":"RAM total (GiB)","available_ram_gib":"RAM disponible (GiB)","temperature_c":"Temperatura (°C)","power_w":"Consumo (W)","gpu_pct":"Utilización de GPU (%)","suggested_threads":"Hilos sugeridos","suggested_context":"Contexto sugerido","suggested_gpu_layers":"Capas GPU sugeridas","puntuacion":"Puntuación técnica","evidence":"Evidencia","diagnostico":"Diagnóstico","diagnostics":"Diagnósticos","candidates":"Oportunidades evaluadas","candidatos":"Oportunidades evaluadas","proposal":"Propuesta","propuesta":"Propuesta","account":"Cuenta","deal":"Ejecución","order":"Orden","ticket":"Identificador de operación"}
STATES={"OK":"Actualizado","PENDING":"Esperando datos","STALE":"Información antigua: no se usa como vigente","ERROR":"Error de consulta","NOT_CONFIGURED":"Requiere configuración o credencial","DISCONNECTED":"Desconectado","UNAVAILABLE":"No disponible","REAL":"Cuenta real","DEMO":"Cuenta de demostración","BUY":"Compra","SELL":"Venta","LIMIT":"Orden limitada","STOP":"Orden por ruptura","RUNNER":"Operación de seguimiento","ADAPTIVE":"Adaptativa","PENDINGS":"Solo pendientes","READ_ONLY":"Solo lectura: no envía órdenes","PREVIEW":"Vista previa de oportunidades","BROKER_ACCEPTED":"Orden aceptada por el bróker","ACCOUNT_ARMED":"Cuenta autorizada","NO_BARS":"No hay suficientes velas","RANKED":"Oportunidades ordenadas","AI_REVIEW_RETURNED":"Revisión neuronal recibida","PROTECTION_ACCEPTED":"Protección actualizada"}
DATES={"time","hora","tick_time","published","indexed_at","scheduled","fetched","closed_at","expires","valid_until"}
def label(k):return NAMES.get(str(k),str(k).replace("_"," ").strip().capitalize())
def value(v,key=""):
    if v is None:return "No disponible"
    if type(v) is bool:return "Sí" if v else "No"
    if type(v) in (int,float):
        if not isfinite(v):return "No disponible"
        if key in DATES and 946684800<=v<=4102444800:return datetime.fromtimestamp(v,timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC")
        if key=="side":return "Compra" if v==1 else "Venta" if v==-1 else "Sin dirección"
        return str(v) if isinstance(v,int) else f"{v:,.6f}".rstrip("0").rstrip(".") if v else "0"
    s=str(v);return LABELS.get(s,STATES.get(s,s.replace("_"," ").capitalize() if s.isupper() and "_" in s else s))
def readable(obj,max_lines=650):
    lines=[]
    def walk(x,depth=0,key=""):
        if len(lines)>=max_lines:return
        pad="  "*min(depth,8)
        if isinstance(x,dict):
            if not x:lines.append(pad+"Sin datos");return
            for k,v in x.items():
                if len(lines)>=max_lines:break
                if isinstance(v,(dict,list,tuple)):
                    lines.append(pad+label(k)+":");walk(v,depth+1,str(k))
                else:lines.append(pad+label(k)+": "+value(v,str(k)))
        elif isinstance(x,(list,tuple)):
            if not x:lines.append(pad+"Sin registros")
            for n,v in enumerate(x[:100],1):
                if len(lines)>=max_lines:break
                if isinstance(v,(dict,list,tuple)):lines.append(pad+"• "+str(n));walk(v,depth+1,key)
                else:lines.append(pad+"• "+value(v,key))
        else:lines.append(pad+value(x,key))
    walk(obj)
    if len(lines)>=max_lines:lines.append("Vista resumida. El registro conserva el detalle técnico.")
    return "\n".join(lines)
def assistant_activity(jobs, voice_state, ready, running, recovery_blocked):
    """One observable operation for the home panel. An idle model is never called loading."""
    if "call" in jobs:
        return {"Escuchando":"Escuchando tu voz…", "Pensando":"Preparando la respuesta…",
                "Hablando":"Hablando…", "Error":"Revisa el audio en IA y voz"}.get(voice_state, "Llamada en curso")
    if "chat" in jobs:
        return "Preparando la respuesta…"
    if "voice" in jobs:
        return "Audio en curso…"
    if any(key.startswith("auto-") or key in ("idea-review", "market-preview") for key in jobs):
        return "Analizando mercados…"
    if "MT5" in jobs:
        return "Leyendo datos de MT5…"
    if recovery_blocked:
        return "Revisar motor en IA y voz"
    if ready and running:
        return "Lista para conversar"
    if running or any(key in jobs for key in ("model-selection", "runtime-start", "runtime-repair")):
        return "Iniciando el modelo…"
    return "Iniciar IA en IA y voz"


def friendly_error(task,error):
    s=str(error).casefold()
    if task=='chat' and getattr(error,'code','') in ('CONTEXT_TOO_SMALL','CONTEXT_CHECK_FAILED','QUEUE_FULL','QUEUE_TIMEOUT','MODEL_CHANGED','GENERATION_TIMEOUT','EMPTY_RESPONSE'):
        return str(error)
    if task=="MT5":
        if any(x in s for x in ("numpy","multiarray","dll load")):return "No se pudo cargar el conector MT5. Reinstala el paquete corregido; revisa Registros."
        if "sin cuenta" in s:return "Abre MetaTrader 5 e inicia sesión en una cuenta real o demo. AKIRA volverá a intentar conectarse."
        return "MetaTrader 5 no responde o está desconectado. Comprueba la cuenta, Internet o selecciona su ejecutable."
    if task in ("call","voice","audio-check"):
        if "azure" in s or "subscription" in s:return "Azure necesita clave y región válidas. También puedes usar voz de Windows."
        if any(x in s for x in ("recognizer","reconocedor","recognition")):return "Windows no tiene un reconocedor compatible. Instala el paquete de voz del idioma o elige otro idioma."
        if any(x in s for x in ("micro","audio","device")):return "Comprueba micrófono, altavoces y permisos de Windows."
        if any(x in s for x in ("model","modelo","127.0.0.1","ia")):return "El modelo local no respondió. Comprueba IA y voz o repara el motor."
        return "No se pudo completar la llamada. Prueba los dispositivos y consulta Registros."
    if task in ("chat","runtime-start","runtime-repair","model-selection"):return "El modelo local no está listo o no respondió. Comprueba IA y voz; puedes reparar el motor."
    return "No se pudo completar la solicitud. Consulta Registros para ver el motivo técnico."

