"""Studio research through the classic source worker and its MT5 actor."""
from datetime import datetime, timezone
from math import isfinite
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QComboBox,
                               QDoubleSpinBox,QLabel,QPushButton,QTextBrowser)


def research_jobs(config):
    from studio059.research_hub import SPECS, NotConfigured
    wanted={'BLS','BLS calendar','News BTC','News XAU','OKX depth','Bybit depth','OKX funding'}
    def request(fn):
        try:
            result=fn()
        except NotConfigured as exc:
            return {'state':'CONFIG_REQUIRED','detail':str(exc)}
        if isinstance(result,list) and not result:
            raise RuntimeError('La fuente respondió sin contenido. Se reintentará en su siguiente consulta.')
        return result
    return {'studio:'+name:(interval,lambda fn=fn:request(fn))
            for name,assets,interval,ttl,fn in SPECS if name in wanted
            and any(config['symbols'].get(s) for s in assets)}


def history(api, symbol, frame, now):
    spans={'M1':60,'M5':300,'M15':900,'M30':1800,'H1':3600,'H4':14400,'D1':86400,'W1':604800}
    if frame not in spans or not isinstance(symbol,str):
        return {'ok':False,'error':'Temporalidad o instrumento inválido.'}
    info=api.symbol_info(symbol)
    if info is None or not info.visible:
        return {'ok':False,'error':'El instrumento debe estar visible en MT5.'}
    before=api.account_info()
    if before is None:return {'ok':False,'error':'MT5 no confirmó la cuenta.'}
    key=lambda a:(a.login,a.server)
    raw=api.copy_rates_from_pos(symbol,getattr(api,'TIMEFRAME_'+frame),1,1200)
    after=api.account_info()
    if after is None or key(after)!=key(before):
        return {'ok':False,'error':'La cuenta cambió durante la lectura del historial.'}
    if raw is None:return {'ok':False,'error':'MT5 no devolvió historial.'}
    fields=('time','open','high','low','close','tick_volume')
    rows=[{k:float(row[k]) for k in fields} for row in raw if float(row['time'])+spans[frame]<=now]
    if any(not all(isfinite(v) for v in row.values()) for row in rows):
        return {'ok':False,'error':'El historial contiene valores inválidos.'}
    if any(a['time']>=b['time'] for a,b in zip(rows,rows[1:])):
        return {'ok':False,'error':'El historial no está ordenado cronológicamente.'}
    return {'ok':True,'bars':rows,'symbol':symbol,'frame':frame,'received':len(rows),
            'account_key':key(before),
            'note':'Velas cerradas recibidas de la cuenta actual de MT5.'}


def ticks(api,symbol,now):
    before=api.account_info()
    if before is None:return {'ok':False,'error':'MT5 sin cuenta confirmada.'}
    start=datetime.fromtimestamp(now-86400,timezone.utc)
    raw=api.copy_ticks_from(symbol,start,30000,api.COPY_TICKS_ALL)
    after=api.account_info()
    if after is None or (after.login,after.server)!=(before.login,before.server):
        return {'ok':False,'error':'La cuenta cambió durante la consulta de ticks.'}
    if raw is None:return {'ok':False,'error':'MT5 no devolvió ticks.'}
    result=[]
    for r in raw:
        ms=int(r['time_msc']);bid=float(r['bid']);ask=float(r['ask'])
        if all(isfinite(x) for x in (ms,bid,ask)) and 0<bid<=ask and now-86400<=ms/1000<=now:
            result.append((ms,bid,ask))
    return {'ok':True,'ticks':result,'account_key':(before.login,before.server),
            'coverage':'Hasta 30,000 ticks del último día. El informe cubre únicamente los ticks recibidos.'}


def study(bridge,symbol,frame,mode,spread,slip,commission):
    from studio059.core import Profile
    from studio059.market import Bar
    from studio059.research_replay import replay_portfolio,stress
    from studio059.learning_lab import walk_forward,rolling_study
    response=bridge.request({'action':'study_history','symbol':symbol,'frame':frame})
    if not response.get('ok'):raise RuntimeError(response.get('error','Historial no disponible.'))
    account_key=response.get('account_key')
    def same_account(data):
        if not account_key or tuple(data.get('account_key') or ())!=tuple(account_key):
            raise RuntimeError('La cuenta cambió entre las lecturas. Ejecuta de nuevo el estudio.')
    bars=[Bar(int(r['time']),r['open'],r['high'],r['low'],r['close'],r['tick_volume']) for r in response['bars']]
    profile=Profile(frame=frame)
    if mode=='Replay de ticks':
        from studio059.tick_lab import Tick,replay_ticks
        data=bridge.request({'action':'study_ticks','symbol':symbol})
        if not data.get('ok'):raise RuntimeError(data.get('error','Ticks no disponibles.'))
        same_account(data)
        result=replay_ticks(symbol,profile,bars,[Tick(*t) for t in data['ticks']],slip,commission)
        result['coverage']=data['coverage']
    elif mode=='Correlaciones macro':
        from studio059.correlations import correlate,fred_history
        history_map={}
        for name in ('BTCUSDm','XAUUSDm'):
            data=bridge.request({'action':'study_history','symbol':name,'frame':'D1'})
            if data.get('ok'):
                same_account(data)
                history_map[name]={datetime.fromtimestamp(int(r['time']),timezone.utc).date().isoformat():r['close'] for r in data['bars']}
        result={}
        for title,code in (('Dólar','DTWEXBGS'),('Rendimiento real','DFII10'),('S&P 500','SP500')):
            try:
                daily=fred_history(code)
                result[title]={name:correlate(closes,daily,code=='DFII10') for name,closes in history_map.items()}
            except Exception as exc:result[title]={'estado':'No disponible','detalle':type(exc).__name__}
        result['Cobertura']='Fechas comunes de MT5 y FRED. Los horarios de cierre pueden diferir.'
    elif mode=='Replay de velas':result=replay_portfolio(symbol,profile,bars,spread,slip,commission)
    elif mode=='Costes y deslizamiento':result=stress(symbol,profile,bars,spread,slip,commission)
    elif mode=='Fuera de muestra':result=walk_forward(symbol,profile,bars,spread+slip+commission)
    else:result=rolling_study(symbol,profile,bars,spread,slip,commission)
    return {'mode':mode,'symbol':symbol,'frame':frame,'received':len(bars),'result':result}


def study_html(payload):
    import html
    def render(value):
        if isinstance(value,dict):
            return '<table>'+''.join('<tr><th align="left">'+html.escape(str(k))+
                '</th><td>'+render(v)+'</td></tr>' for k,v in value.items())+'</table>'
        if isinstance(value,list):return ''.join('<p>'+render(v)+'</p>' for v in value)
        if isinstance(value,float):return f'{value:.4f}'
        return html.escape(str(value))
    return render(payload)


class StudyDialog(QDialog):
    def __init__(self,window):
        super().__init__(window)
        self.window=window;self.future=None;self.setWindowTitle('Análisis · Replay y comparación')
        self.resize(900,680);layout=QVBoxLayout(self);row=QHBoxLayout()
        self.symbol=QComboBox();self.symbol.addItems([s for s,on in window.cfg['symbols'].items() if on])
        self.frame=QComboBox();self.frame.addItems(['M15','M30','H1','H4'])
        self.mode=QComboBox();self.mode.addItems(['Replay de velas','Replay de ticks','Costes y deslizamiento','Fuera de muestra','Comparación por períodos','Correlaciones macro'])
        for widget in (self.symbol,self.frame,self.mode):row.addWidget(widget)
        layout.addLayout(row);costs=QHBoxLayout();self.cost_fields=[]
        for title in ('Spread','Deslizamiento','Comisión equivalente'):
            costs.addWidget(QLabel(title));field=QDoubleSpinBox();field.setDecimals(6);field.setRange(0,100000)
            self.cost_fields.append(field);costs.addWidget(field)
        layout.addLayout(costs)
        current=(window.controller.view.get('symbols') or {}).get(self.symbol.currentText(),{})
        self.cost_fields[0].setValue(float(current.get('spread') or 0))
        note=QLabel('Costes expresados en unidades del precio por operación. Replay OHLC con prioridad del stop en velas ambiguas. Los resultados se muestran en R o distancia de precio.')
        note.setWordWrap(True);layout.addWidget(note)
        self.run_button=QPushButton('▶ Ejecutar estudio');self.run_button.clicked.connect(self.run);layout.addWidget(self.run_button)
        self.output=QTextBrowser();self.output.setOpenExternalLinks(True);layout.addWidget(self.output,1)
        self.timer=QTimer(self);self.timer.setInterval(250);self.timer.timeout.connect(self.poll)
        self.finished.connect(self.finish)
        self.output.setHtml(study_html({'Cierres confirmados':len(window.controller.view.get('confirmed_strategy_outcomes') or []),
                                      'Explicación':'El estudio usa las estrategias de 0.5.9 y el historial de MT5. Los parámetros elegidos se evalúan sobre un período posterior.'}))

    def run(self):
        if self.future:return
        if not self.window.controller.view.get('connected'):
            self.output.setPlainText('Conecta MT5 para leer el historial.');return
        self.run_button.setEnabled(False);self.output.setPlainText('Leyendo velas cerradas y calculando resultados…')
        self.future=self.window.controller.io.submit(study,self.window.controller.bridge,self.symbol.currentText(),
            self.frame.currentText(),self.mode.currentText(),*(f.value() for f in self.cost_fields))
        self.timer.start()

    def poll(self):
        if not self.future or not self.future.done():return
        self.timer.stop()
        try:self.output.setHtml(study_html(self.future.result()))
        except Exception as exc:self.output.setPlainText(str(exc))
        self.future=None;self.run_button.setEnabled(True)

    def finish(self,*args):
        self.timer.stop()
        if self.future:self.future.cancel()
