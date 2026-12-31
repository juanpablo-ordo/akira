"""UI explanations. None of these strings authorize execution."""
from math import isfinite
import time,re

HELP={
'trade_pct':'Porcentaje máximo que puede comprometer una sola operación. También se respetan los límites del instrumento.',
'portfolio_pct':'Suma las reservas de todas las posiciones, pendientes y envíos pendientes de confirmación, incluso manuales.',
'symbol_pct':'Limita el riesgo acumulado en un mismo activo, aunque queden fondos para el otro.',
'daily_loss_pct':'Pausa nuevas entradas si las pérdidas realizadas del día alcanzan este porcentaje.',
'max_drawdown_pct':'Compara el patrimonio actual con la referencia de capital para limitar la caída acumulada.',
'one_position_per_symbol':'Evita abrir una segunda posición del mismo activo mientras siga activa la primera.',
'strict_pending_quality':'Exige a cada zona alternativa los mismos filtros que a la propuesta principal.',
'loss_streak_limit':'Número de pérdidas consecutivas de Akira que inicia la pausa, si está habilitada.',
'loss_pause_hours':'Horas sin nuevas entradas tras alcanzar la racha configurada. La gestión continúa.',
'fomc_pause':'Reserva un intervalo alrededor de las decisiones de tipos de la Reserva Federal.',
'macro_pause':'Evita nuevas entradas alrededor de los anuncios macroeconómicos de EE. UU. indicados.',
'europe_pause':'Aplica el intervalo a decisiones del BCE y del Banco de Inglaterra.',
'event_pause_minutes':'Con 15, el intervalo empieza 15 minutos antes y termina 15 minutos después.',
'breakeven_at_r':'1 R equivale a la distancia de riesgo inicial. Con 1, al avanzar esa distancia se evalúa llevar el SL al equilibrio.',
'trail_at_r':'Avance mínimo en unidades del riesgo inicial para empezar a seguir el movimiento con el SL.',
'trail_atr':'Distancia del seguimiento en múltiplos de la volatilidad ATR. Un valor mayor deja más espacio.',
'minimum_hold_seconds':'Tiempo que debe pasar desde la entrada antes de ajustar la protección.',
'modify_seconds':'Tiempo mínimo entre solicitudes de modificación del SL o TP. Evita saturar MT5.',
'runner_structure_only':'Exige estructura de mercado para gestionar runners. La protección de avance tiene su propio interruptor.',
'pending_fills_as_runners':'Aplica la gestión de runners a las pendientes propias que MT5 convierta en posiciones.',
'respect_entry_horizon':'Conserva el marco temporal original para evitar ajustes por ruido de plazos menores.',
'extend_targets':'Permite proponer un TP más lejano cuando la estructura lo respalda. No aumenta el lote.',
'risk_mode':'Elige si el límite del activo se expresa en dinero, porcentaje o se hereda de los ajustes generales.',
'risk_value':'Cantidad o porcentaje según la unidad elegida arriba. Al heredar, se usa el límite general.',
'lot_mode':'Automático calcula volumen según riesgo y SL. Fijo solicita el lote indicado si cumple los límites.',
'strategy':'Selecciona una estrategia solo para este instrumento. Heredar conserva la elegida en Operaciones.',
'lot':'Volumen inicial en lotes. Debe ser compatible con el mínimo y el paso del bróker.',
'lot_cap':'Techo adicional del volumen, incluso si el cálculo automático admite más lotes.',
'max_positions':'Número máximo de posiciones simultáneas del instrumento, sujeto también al límite global.',
'max_pending':'Número máximo de órdenes en espera del activo. El mapa puede proponer más zonas que las financiables.',
'daily_loss':'Pérdida realizada de este instrumento que pausa sus nuevas entradas hasta el siguiente día UTC.',
'exposure_cap':'Suma máxima de riesgo reservado para el activo. El presupuesto compartido sigue aplicándose.'}

def bands(source,scope,stale=False):
    if stale or source.get('status') not in ('ESTIMATED','PROVIDER_MODELLED'):return ()
    out=[]
    for row in source.get('bands') or []:
        values=(row.get('low'),row.get('high'),row.get(scope))
        if not all(type(x) in (int,float) and isfinite(x) for x in values):continue
        lo,hi,intensity=values
        if 0<lo<hi and 0<intensity<=100:out.append((lo,hi,intensity))
    return tuple(sorted(out,key=lambda x:-x[2])[:32])

def activity(view,symbol):
    status=(view.get('status') or {}).get(symbol) or {}
    if status.get('state')!='BLOQUEO DE RIESGO':return ''
    ledger=view.get('portfolio_risk') or {}
    if ledger.get('available_usd')==0 and ledger.get('rows'):
        return 'Análisis activo · presupuesto compartido agotado'
    return 'Análisis activo · riesgo de entrada superior al límite'

def title(row):
    name=row.get('name','')
    label='Akira · '+name if not name.startswith('Akira') else name
    if row.get('spec') or row.get('research_only'):return label+' · variante en prueba'
    return label+' · con filtros adaptativos'

def weakness(row):
    key=str(row.get('base_family') or row.get('id',''))
    if 'RANGO' in key:return 'Riesgo de ruptura del rango. Vigilar compresión y esperar rechazo.'
    if 'REVERSION' in key:return 'Una mecha aislada puede fallar. Confirmar la recuperación del nivel.'
    if 'RETROCESO' in key:return 'El retroceso puede convertirse en giro. Revisar dirección H1 y recuperación M15.'
    if 'RUNNER' in key or 'RUPTURA' in key:return 'Una ruptura con volumen extremo puede agotarse. Revisar retesteo, noticias y saturación M5.'
    return 'Un cambio de régimen puede invalidar la tesis. Contrastar el rango M15, el impulso M5 y la vigencia de las fuentes.'

def quote(symbol,row,connected,now):
    stamp=row.get('quote_time')
    bid,ask=row.get('bid'),row.get('ask')
    if (not connected or not all(type(x) in (float,int) and isfinite(x) and x>0 for x in (stamp,bid,ask))
        or not 0<=now-stamp<=15 or bid>ask):return None
    return f'{symbol} en MT5 · bid {bid:,.2f} · ask {ask:,.2f} · hace {int(now-stamp)} s.'

def level_text(p):
    side={1:'BUY',-1:'SELL'}.get(p.get('side'))
    if not side:return ''
    prices=[p.get(k) for k in ('entry','sl','tp')]
    if not all(type(v) in (int,float) and isfinite(v) and v>0 for v in prices):return ''
    e,s,t=prices
    if not (s<e<t if side=='BUY' else t<e<s):return ''
    return f"{side} {p.get('kind') or 'RUNNER'} · entrada {e:,.2f} · SL {s:,.2f} · TP {t:,.2f}"

def fresh_answer(text,view,now=None):
    """Current, read-only consultations. Never route a trading command through here."""
    from decision_brain import folded
    msg=folded(text)
    if re.search(r'\b(?:abre|abrir|vend\w*|compr\w*|pon\w*|met\w*|ejecut\w*|cierr\w*|cancel\w*|modific\w*|activ\w*|orden\w*|oper\w*|ayer|histor\w*|manana|web|internet|estrategia\w*|coloca\w*|quita\w*|mueve|ajusta\w*|crea\w*|envia\w*|elimina\w*|mis|cuenta|saldo|margen|riesgo|abrelo|deten\w*)\b',msg):return
    if any(x in msg for x in ('youtube','http','objetivo','llegar','subira','bajara')):return
    symbols=[s for s,rx in [('BTCUSDm',r'\b(?:btc\w*|bitcoin)\b'),('XAUUSDm',r'\b(?:oro|gold|xau\w*)\b')] if re.search(rx,msg)]
    if not symbols:return
    plans=bool(re.search(r'\b(?:pendientes?|runners?|escenarios?|mapa)\b',msg))
    news='noticia' in msg
    briefing=bool(re.search(r'\b(?:resumen|panorama|como (?:va|esta|anda)n?|analisis actual|que pasa)\b',msg))
    if plans and not re.search(r'\b(?:muestra\w*|dime|lee\w*|ver|que|cuales|como|resumen|consulta\w*)\b',msg):return
    if not (news or plans or briefing or re.search(r'\b(?:precio|cotiza\w*|cuanto vale|a cuanto|en cuanto|cuanto cuesta)\b',msg)):return
    now=time.time() if now is None else now
    out=[]
    for symbol in symbols:
        row=(view.get('symbols') or {}).get(symbol) or {}
        tick=quote(symbol,row,view.get('connected'),now)
        out.append(tick or 'No tengo una cotización MT5 vigente de '+symbol+'. Comprueba la conexión y la hora del último tick.')
        if news or briefing:
            events=[e for e in (view.get('research') or {}).get('events',[]) if symbol in e.get('symbols',[])
                and isinstance(e.get('published_utc'),(int,float)) and 0<=now-e['published_utc']<1800 and e.get('title')]
            events.sort(key=lambda e:-e['published_utc'])
            for e in events[:2]:
                out.append(f"Titular de hace {int(now-e['published_utc'])//60} min · {str(e['title'])[:150]}")
            if not events:out.append('Sin titulares recientes para este activo en las fuentes consultadas.')
        if not tick:continue
        stamp=row.get('last_analysis_at')
        if not (plans or briefing):continue
        if not isinstance(stamp,(int,float)) or not 0<=now-stamp<=15:
            out.append('Esperando un análisis reciente. Se omiten los niveles anteriores.')
            continue
        idea=((row.get('scenario') or {}).get('tactic') or {}).get('idea')
        if idea:out.append(idea)
        if plans:
            levels=[level_text(p) for p in row.get('scenario_book',[]) if not p.get('confirmed')]
            runner=row.get('runner') or {}
            item=level_text(runner.get('plan') or {})
            out.append('Escenarios de análisis. Esta consulta no envía órdenes.')
            valid=list(dict.fromkeys(t for t in levels if t))
            out.extend(valid[:6] or ['Sin escenarios pendientes con entrada, SL y TP válidos.'])
            out.append('Runner · '+(item or runner.get('state') or 'sin señal confirmada'))
            if (view.get('portfolio_risk') or {}).get('available_usd')==0:
                out.append('Presupuesto compartido agotado. Solo seguimiento.')
    return '\n'.join(out)

def operation_status(view,cfg,private):
    if not view.get('connected'):return 'Conecta MT5 para comprobar los permisos.'
    execution=(view.get('configured_execution') or {}).get('execution') or cfg['execution']
    runner=(view.get('configured_execution') or {}).get('runner') or cfg['runner']
    active=view.get('mode')=='trade' and not view.get('paused')
    parts=['Operativa iniciada' if active else 'Solo análisis · pulsa Iniciar operativa en la barra superior para enviar']
    if not runner.get('enabled'):parts.append('Runner desactivado en Ajustes → Operación')
    elif execution.get('pending_only'):parts.append('Para runners directos, activa Permitir entradas directas y guarda')
    else:parts.append('Entradas directas habilitadas, sujetas a revisión')
    ledger=view.get('portfolio_risk') or {}
    if ledger.get('available_usd')==0:
        manual=sum(r.get('reserved_usd',0) for r in ledger.get('rows',[]) if not r.get('owned'))
        parts.append('Presupuesto agotado · siguen el análisis y la gestión propia')
        if manual:parts.append('Reserva manual o externa'+('' if private else f" de {manual:,.2f} {ledger.get('currency','')}"))
    return ' · '.join(parts)
