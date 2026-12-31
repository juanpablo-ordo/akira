"""Permission is one-shot. Only the dedicated preview belongs to the session."""
import time
import threading
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog,QLabel,QHBoxLayout,QVBoxLayout,QMessageBox,
                                QPlainTextEdit,QTabWidget,QWidget)
from studio_widgets import DataTable,button
from live_markets import CHANNELS,current

def enabled(w):
    cfg=w.controller.cfg
    return (cfg['research'].get('enabled') and cfg['research'].get('youtube')
            and cfg.get('extensions',{}).get('youtube',{}).get('enabled'))

def suggest(w,view):
    if w.controller.preview or not enabled(w) or getattr(w,'_live_cancel',None):return
    now=time.time()
    if now<getattr(w,'_live_due',0):return
    w._live_due=now+10
    research=view.get('research') or {}
    history=(research.get('multimedia') or {}).get('rows',[])
    for row in (research.get('directos') or {}).get('rows',[]):
        if not current(row,now):continue
        entry=next((r for r in history if r.get('url')==row['url']),{})
        if entry.get('code') not in ('NO_CONTENT','FORMAT','NETWORK_ERROR','AUTH_REQUIRED','MISSING_RUNTIME') or not 0<=now-entry.get('observed',0)<600:continue
        monitor=getattr(w,'monitor',None)
        if monitor and monitor.handles(row,entry):continue
        title='Directo de '+row['name']
        reason=('YouTube pidió iniciar sesión. No accederé a tu cuenta y el reproductor puede seguir restringido.'
                if entry['code']=='AUTH_REQUIRED' else 'No pude estudiar el directo público.')
        body=reason+' ¿Me permites abrir YouTube y usar su pestaña durante 90 segundos? Reproduciré solo ese directo en una ventana aislada y tomaré una muestra de 12 s de imagen y audio. Puedes detenerla.'
        if not w.controller.notices.add_once(title,body,'tab:'+row['url'],severity='info'):continue
        w._live_due=now+900
        box=QMessageBox(w)
        box.setWindowTitle(title)
        box.setText(body)
        accept=box.addButton('Permitir una vez',QMessageBox.ButtonRole.AcceptRole)
        deny=box.addButton('Ahora no',QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(deny)
        def finish(*_):
            if box.clickedButton()==accept and current(row,time.time()) and enabled(w):
                open_panel(w)
                w.live_panel.launch(dict(row))
            box.deleteLater()
        box.finished.connect(finish)
        QTimer.singleShot(40000,box,box.reject)
        box.setWindowModality(Qt.WindowModality.NonModal)
        box.show()
        w._tab_permission=box
        break

def strategies(view):
    research=view.get('research') or {}
    result=[]
    for sym,row in (view.get('symbols') or {}).items():
        if not sym.startswith(('BTC','XAU')):continue
        scenario=row.get('scenario') or {}
        sources=[c['name'] for c in research.get('fusion',{}).get(sym,{}).get('components',[]) if c.get('weight',0)>0]
        result.extend([sym+'   /   '+scenario.get('state','Sin datos'),
                       scenario.get('summary','Esperando velas cerradas.'),
                       'Fuentes con peso en el análisis · '+(', '.join(sources) or 'ninguna'),
                       'Muestras con menciones de euforia o pánico · '+(', '.join(research.get('crowd',{}).get(sym[:3],[])) or 'ninguna')])
        for item in (row.get('scenario_book') or [])[:6]:
            side={1:'BUY',-1:'SELL'}.get(item.get('side'),str(item.get('side') or '—'))
            result.append(side+'   '+'   '.join(str(item.get(k) or '—') for k in ('kind','entry','sl','tp'))+
                          '   ·   '+str(item.get('block_reason') or item.get('scenario_state') or item.get('reason') or 'propuesta'))
        runner=row.get('runner') or {}
        from studio_guidance import level_text
        result.append('Runner · '+str(runner.get('detail') or runner.get('state') or 'en espera'))
        level=level_text(runner.get('plan') or {})
        if level:result.append('Escenario sin envío · '+level)
        checks=[r for r in row.get('broadcast_checks',[]) if r['expires']>time.time()]
        if checks:
            result.append('Contraste de directos con velas cerradas · simulación')
            for check in checks:
                result.append(' · '.join([check['name'],', '.join(check['channels']),
                    ('BUY ' if check['side']==1 else 'SELL ')+str(check['kind']),str(check['entry']),
                    'cumple' if check['passed'] else 'no cumple']))
        result.append('')
    ledger=view.get('portfolio_risk') or {}
    if ledger.get('available_usd')==0:
        result.append('Presupuesto compartido agotado. Continúa el estudio de las entradas. Se vuelve a evaluar al cambiar las reservas de MT5.')

    lab=(research.get('strategy_lab') or {}).get('adaptation') or {}
    if research.get('live_topics'):
        result.append('Temas de las muestras recientes')
        for key,names in research['live_topics'].items():
            result.append(key+' · '+', '.join(names))
    if lab.get('profiles'):
        result.append('Hipótesis en seguimiento')
        for row in lab['profiles']:
            result.append(row['name']+' · '+', '.join(row.get('assets',[]))+' · '+row['rule'])
    for policy in lab.get('policies',[]):
        result.append('Filtro validado · '+str(policy['code'])+' · '+' / '.join(map(str,policy.get('group',[]))))
    if lab.get('studies'):
        result.append('Laboratorio   /   comparación con la estrategia base')
        for study in lab['studies'][:20]:
            hold=study.get('holdout') or {}
            delta=float(hold.get('improvement_net_r') or 0)
            result.append(' / '.join(map(str,study.get('group',[])))+' · '+('Revisar posible deterioro' if delta<0 else 'Medición de la variante'))
            result.append(' · '.join([str(study.get('code')),str(study.get('state')),str(hold.get('n',0))+' casos posteriores',
                                     f'{delta:+.2f} R frente a la base']))
    return '\n'.join(result) or 'Conecta MT5 para ver los escenarios de BTC y oro.'

class LivePanel(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.w=w
        self.setWindowTitle('AKIRA   /   Directos y estrategias')
        self.resize(820,620)
        layout=QVBoxLayout(self)
        self.notice=QLabel()
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        tabs=self.tabs=QTabWidget()
        layout.addWidget(tabs)
        channel=QWidget()
        box=QVBoxLayout(channel)
        self.table=DataTable(['Canal','Mercado','Estado','Título de la emisión'])
        for i,width in enumerate((185,105,172)):self.table.setColumnWidth(i,width)
        box.addWidget(self.table,1)
        actions=QHBoxLayout()
        self.start=button('ABRIR YOUTUBE CON PERMISO',self.ask,'primary')
        self.share=button('COMPARTIR PESTAÑA',lambda:self.ask(True))
        self.stop=button('DETENER',self.cancel)
        actions.addWidget(self.start)
        actions.addWidget(self.share)
        actions.addWidget(self.stop)
        actions.addWidget(button('AJUSTES DE FUENTES',self.settings))
        box.addLayout(actions)
        self.frame=QLabel()
        self.frame.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.frame.hide()
        box.addWidget(self.frame)
        self.output=QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMaximumHeight(125)
        box.addWidget(self.output)
        tabs.addTab(channel,'Directos')
        self.history=QPlainTextEdit()
        self.history.setReadOnly(True)
        tabs.addTab(self.history,'Análisis automático')
        self.plan=QPlainTextEdit()
        self.plan.setReadOnly(True)
        tabs.addTab(self.plan,'Estrategias   /   lado · tipo · entrada · SL · TP')
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.finished.connect(self.leave)
        self.table.itemSelectionChanged.connect(self.buttons)

    def open_panel(self):
        self.refresh()
        self.show()
        self.raise_()
        self.timer.start(1500)

    def leave(self,*_):
        self.cancel()
        self.timer.stop()

    def settings(self):
        self.close()
        self.w.open_settings(3)

    def refresh(self):
        view=self.w.controller.view
        data=(view.get('research') or {}).get('directos') or {}
        if not enabled(self.w):
            self.cancel()
            message='Activa la integración de YouTube y la investigación de vídeos en Ajustes de fuentes. Guarda ambos cambios.'
        else:
            message=data.get('detail') or 'Esperando la primera consulta. Se revisan dos canales por turno.'
        self.notice.setText(message)
        found={r['name']:r for r in data.get('rows',[]) if r.get('name')}
        rows=[]
        for name,region,_ in CHANNELS:
            row=found.get(name,{})
            status=row.get('status','En espera')
            if status=='live':status='En directo' if current(row,time.time()) else 'Por verificar'
            if status=='unconfirmed':status='Sin confirmar'
            if status=='recorded':status='Grabación · sin directos'
            rows.append((name,[name,region,status,row.get('title','')],row))
        self.table.update_rows(rows)
        from public_media import summary
        context=view.get('research') or {}
        history=summary(context.get('multimedia'))
        browser=[r for r in context.get('broadcasts',[]) if not r.get('code') and r.get('excerpt')]
        if browser:
            history='\n'.join('Ventana autorizada · '+r['name']+' · '+r['excerpt'] for r in browser)+'\n\n'+history
        if history!=self.history.toPlainText():self.history.setPlainText(history)
        text=strategies(view)
        if self.plan.toPlainText()!=text:self.plan.setPlainText(text)
        self.buttons()

    def buttons(self):
        busy=getattr(self.w,'_live_cancel',None) is not None
        row=self.table.rows.get(self.table.selected_key(),{})
        self.start.setEnabled(bool(enabled(self.w) and not busy and current(row,time.time())))
        self.share.setEnabled(self.start.isEnabled())
        self.stop.setEnabled(busy)

    def cancel(self):
        event=getattr(self.w,'_live_cancel',None)
        if event:
            event.set()
            self.frame.clear()
            self.frame.hide()
            self.output.setPlainText('Muestreo cancelado. Se descartará el resultado.')

    def ask(self,shared=False):
        row=dict(self.table.rows.get(self.table.selected_key(),{}))
        if not enabled(self.w) or not current(row,time.time()) or getattr(self.w,'_live_cancel',None):return
        box=QMessageBox(self)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setWindowTitle('Permiso para una emisión')
        box.setText('¿Puedo abrir una pestaña temporal de YouTube para revisar '+row['name']+'?\n'+row['url']+
            '\n\nLa sesión dura hasta 90 s. Selecciona esa misma pestaña con audio para estudiar 12 s. No capturaré tu escritorio, tu micrófono ni otras apps. El análisis local puede tardar más. Puedes detenerlo aquí.')
        if not shared:
            box.setText('¿Me permites controlar una ventana nueva durante 90 segundos para reproducir '+row['name']+'?\n'+row['url']+
                '\nTomaré 12 s de imagen y sonido del reproductor. No usaré tu cuenta, escritorio ni micrófono. Puedes detenerlo en cualquier momento.')
        box.setStandardButtons(QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        QTimer.singleShot(45000,box,box.reject)
        if box.exec()!=QMessageBox.StandardButton.Yes or not self.isVisible() or not enabled(self.w):return
        self.launch(row,shared)

    def launch(self,row,shared=False):
        if getattr(self.w,'_live_cancel',None) or not enabled(self.w) or not current(row,time.time()):return
        c=self.w.controller
        self.tabs.setCurrentIndex(0)
        self.frame.hide()
        self.output.setPlainText('Comprobando la emisión y preparando la muestra…')
        event=threading.Event()
        if hasattr(self.w,'monitor'):self.w.monitor.halt()
        self.w._live_cancel=event
        settings=dict(c.cfg['assistant'])
        self.buttons()
        def receive_clip(clip,error):
            if event.is_set() or not clip or not self.isVisible() or not enabled(self.w):
                self.receive('live_result',{'error':error or 'No se recibió la muestra.'})
                return
            from broadcast_player import analyze
            observed=time.time()
            self.output.setPlainText('Muestra recibida. Analizando voz e imágenes en segundo plano…')
            def process():
                try:return analyze(row,c.folder,settings,event,clip,observed)
                except InterruptedError:return {'error':'Sesión cancelada o muestra vencida.'}
                except Exception:return {'error':'No se pudo interpretar la muestra. Comprueba el audio y los componentes locales.'}
            if not c.job('sample_live',process,'live_result'):
                self.receive('live_result',{'error':'Ya hay otra muestra en proceso.'})
        if not shared:
            try:
                from broadcast_player import launch
                self.player=launch(self,row,event,receive_clip)
            except Exception:
                receive_clip('','No se pudo iniciar el navegador integrado. Selecciona Compartir pestaña para usar Chrome o Edge.')
            return
        def work():
            try:
                from broadcast_window import watch
                return watch(row,c.folder,settings,event)
            except InterruptedError:
                return {'error':'Sesión terminada sin recibir una muestra.'}
            except Exception as error:
                from public_media import failure
                return {'error':failure(error)[1]}
        if not c.job('sample_live',work,'live_result'):
            self.w._live_cancel=None
            self.output.setPlainText('Hay otra tarea en curso. Reintenta después.')
        self.buttons()

    def receive(self,kind,data):
        event=getattr(self.w,'_live_cancel',None)
        if kind=='live_result':
            self.w._live_cancel=None
            self.buttons()
        if not event or event.is_set() or not enabled(self.w) or not self.isVisible():return
        if kind=='live_frame':
            pix=QPixmap()
            if pix.loadFromData(data):
                self.frame.setPixmap(pix.scaledToHeight(135,Qt.TransformationMode.SmoothTransformation))
                self.frame.show()
            self.output.setPlainText('Fotograma recibido. Analizando la muestra localmente…')
            return
        self.buttons()
        body=data.get('body','')
        if data.get('error'):
            self.output.setPlainText(data['error'])
            return
        self.output.setPlainText(data['name']+' · '+data.get('note','')+'\n'+(body or 'Sin contenido utilizable. La muestra no se aplica a decisiones.'))
        if body:
            self.w.controller.request(dict(action='live_sample',**{k:data[k] for k in ('body','observed','name','url')}))

def open_panel(w):
    if not hasattr(w,'live_panel'):w.live_panel=LivePanel(w)
    w.live_panel.open_panel()
