"""Bounded decision history with no account identifiers or broker writes."""
from snapshot_copy import snapshot_copy
from movement import movement

def report_copy(view):
    result=snapshot_copy({k:v for k,v in view.items() if k!='symbols'})
    result['symbols']={}
    for symbol,info in view.get('symbols',{}).items():
        record=snapshot_copy({k:v for k,v in info.items() if k!='bars_by_timeframe'})
        if 'bars_by_timeframe' in info:
            record['bars_by_timeframe']={tf:[b.copy() for b in bars]
                 for tf,bars in info['bars_by_timeframe'].items()}
        result['symbols'][symbol]=record
    return result

def reason_class(text):
    # Fixed messages only. Broker text can include IDs or account figures.
    raw=str(text).casefold()
    for key,description in (
        ('pérdidas del mismo lado','Esperando alineación M15/H1 y una vela M15 de recuperación'),
        ('posterior al cierre perdedor','Falta una vela M15 completa tras la pérdida'),
        ('contra el impulso','Falta recuperación M5 antes de entrar contra M15'),
        ('rechaz','Rechazo de la propuesta'),
        ('revisión ia','Falta una aprobación vigente de la IA'),
        ('margen','Comprobar margen disponible'),
        ('presupuesto','El riesgo debe caber en el presupuesto'),
        ('spread','Comprobar el coste del diferencial'),
        ('retest','Esperando confirmación del retroceso'),
        ('historial','Comprobar historial de velas'),
        ('cotización','Comprobar vigencia de la cotización')):
        if key in raw:return description
    return ''

def record(history,symbol,now,status,runner,frames,plans):
    frame=frames.get('M5')
    signal=movement(frame.bars,now) if frame else None
    impulse=(signal.stamp,signal.side) if signal and signal.side else None
    state=status.get('state','Sin lectura')
    direct=runner.get('state','')
    rows=history.setdefault(symbol,[])
    keys=(state,direct,impulse,len(plans),reason_class(status.get('detail')),reason_class(runner.get('detail')))
    if rows and rows[-1]['keys']==keys and 0<=now-rows[-1]['at']<60:return
    rows.append(dict(keys=keys,at=now,state=state,detail=str(status.get('detail',''))[:320],
                     runner=direct,runner_detail=str(runner.get('detail',''))[:260],
                     movement=signal.description() if impulse else '',count=len(plans)))
    del rows[:-120]

def describe(view,private=False):
    from datetime import datetime
    out=['Historial de esta sesión · hasta 120 cambios o muestras por activo.',
         'Los conteos son propuestas. Solo MT5 puede confirmar su ejecución.']
    for symbol,rows in (view.get('decision_log') or {}).items():
        out.append('\n'+symbol)
        status=(view.get('ai_execution_review') or {}).get(symbol)
        if status:
            out.append('Último dictamen solicitado · '+status['state']+
                       ' · espera '+str(status.get('elapsed_seconds',0))+' s')
        for r in reversed(rows):
            out.append(datetime.fromtimestamp(r['at']).strftime('%H:%M:%S')+
                       ' · '+r['state']+' · '+str(r['count'])+' propuestas')
            if r['movement']:out.append(r['movement'])
            detail=reason_class(r['detail']) if private else r['detail']
            if detail:out.append(detail)
            runner=reason_class(r['runner_detail']) if private else r['runner_detail']
            if r['runner']:out.append('Runner · '+r['runner']+(' · '+runner if runner else ''))
    if not view.get('decision_log'):out.append('Esperando un ciclo de mercado.')
    if private:out.append('El modo privado oculta importes y detalles de la cuenta.')
    return '\n'.join(out)
