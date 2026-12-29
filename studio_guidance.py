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
    return ('Akira · '+name if not name.startswith('Akira') else name)+(' · en prueba' if row.get('spec') else '')

def weakness(row):
    key=str(row.get('base_family') or row.get('id',''))
    if 'RANGO' in key:return 'Riesgo de ruptura del rango. Vigilar compresión y esperar rechazo.'
    if 'REVERSION' in key:return 'Una mecha aislada puede fallar. Confirmar la recuperación del nivel.'
    if 'RETROCESO' in key:return 'El retroceso puede convertirse en giro. Revisar dirección H1 y recuperación M15.'
    if 'RUNNER' in key or 'RUPTURA' in key:return 'Una ruptura con volumen extremo puede agotarse. Revisar retesteo, noticias y saturación M5.'
    return 'Un cambio de régimen puede invalidar la tesis. Contrastar el rango M15, el impulso M5 y la vigencia de las fuentes.'

def fresh_answer(text,view,now=None):
    """Read-only, deterministic questions shared by chat and call. Never handle commands."""
    from decision_brain import folded,target_symbol
    msg=folded(text)
    if re.search(r'\b(?:abre|abrir|vend\w*|compr\w*|pon\w*|met\w*|ejecut\w*|cierr\w*|cancel\w*|modific\w*|activ\w*|orden\w*|pendient\w*|runner\w*|oper\w*|analiz\w*|noticia\w*|ayer|histor\w*|manana|web|internet|estrategia\w*)\b',msg):return
    target=target_symbol(msg)
    if target=='ALL' or not re.search(r'\b(?:precio|cotiza\w*|cuanto vale|a cuanto|en cuanto|cuanto cuesta)\b',msg):return
    if any(x in msg for x in ('youtube','http','objetivo','llegar','subira','bajara')):return
    now=time.time() if now is None else now
    row=next((v for s,v in (view.get('symbols') or {}).items() if s.startswith(target[:3])),{})
    stamp=row.get('quote_time') or 0
    bid,ask=row.get('bid'),row.get('ask')
    if (not view.get('connected') or not all(type(x) in (float,int) and isfinite(x) and x>0 for x in (stamp,bid,ask))
        or not 0<=now-stamp<=15 or bid>ask):
        return 'No tengo una cotización MT5 vigente de '+target+'. Comprueba la conexión y la hora del último tick.'
    return f'{target} en MT5 · bid {bid:,.2f} · ask {ask:,.2f} · hace {int(now-stamp)} s.'
