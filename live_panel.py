"""Permission is one-shot. Only the dedicated preview belongs to the session."""
import time
import threading
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog,QLabel,QHBoxLayout,QVBoxLayout,QMessageBox,
                                QPlainTextEdit,QTabWidget,QWidget)
from studio_widgets import DataTable,button
from live_markets import CHANNELS,current,inspect_live

def enabled(w):
    cfg=w.controller.cfg
    return (cfg['research'].get('enabled') and cfg['research'].get('youtube')
            and cfg.get('extensions',{}).get('youtube',{}).get('enabled'))

def suggest(w,view):
    if w.controller.preview or not enabled(w) or getattr(w,'_live_cancel',None):return
    now=time.time()
    if now<getattr(w,'_live_due',0):return
    w._live_due=now+10
    for row in ((view.get('research') or {}).get('directos') or {}).get('rows',[]):
        if not current(row,now):continue
        title='Directo de '+row['name']
        body='¿Me permites revisar una muestra de 12 s en mi ventana? Abre Fuentes → Directos y estrategias para autorizarla.'
        if w.controller.notices.add_once(title,body,'live:'+row['url'],severity='info'):
            w.controller.emit('notice',dict(title=title,body=body,severity='info'))
            w._live_due=now+600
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
        result.extend(['Runner · '+str(runner.get('detail') or runner.get('state') or 'en espera'),''])
    lab=(research.get('strategy_lab') or {}).get('adaptation') or {}
    if lab.get('studies'):
        result.append('Laboratorio   /   comparación con la estrategia base')
        for study in lab['studies'][:20]:
            hold=study.get('holdout') or {}
            delta=float(hold.get('improvement_net_r') or 0)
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
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        tabs=QTabWidget()
        layout.addWidget(tabs)
        channel=QWidget()
        box=QVBoxLayout(channel)
        self.table=DataTable(['Canal','Mercado','Estado','Título de la emisión'])
        for i,width in enumerate((185,105,172)):self.table.setColumnWidth(i,width)
        box.addWidget(self.table,1)
        actions=QHBoxLayout()
        self.start=button('REVISAR MUESTRA',self.ask,'primary')
        self.stop=button('DETENER',self.cancel)
        actions.addWidget(self.start)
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
            rows.append((name,[name,region,status,row.get('title','')],row))
        self.table.update_rows(rows)
        text=strategies(view)
        if self.plan.toPlainText()!=text:self.plan.setPlainText(text)
        self.buttons()

    def buttons(self):
        busy=getattr(self.w,'_live_cancel',None) is not None
        row=self.table.rows.get(self.table.selected_key(),{})
        self.start.setEnabled(bool(enabled(self.w) and not busy and current(row,time.time())))
        self.stop.setEnabled(busy)

    def cancel(self):
        event=getattr(self.w,'_live_cancel',None)
        if event:
            event.set()
            self.frame.clear()
            self.frame.hide()
            self.output.setPlainText('Muestreo cancelado. Se descartará el resultado.')

    def ask(self):
        row=dict(self.table.rows.get(self.table.selected_key(),{}))
        if not enabled(self.w) or not current(row,time.time()) or getattr(self.w,'_live_cancel',None):return
        box=QMessageBox(self)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setWindowTitle('Permiso para una emisión')
        box.setText('¿Me permites controlar esta ventana para revisar '+row['name']+'?\n'+row['url']+
            '\n\nTomaré hasta 12 s de audio e imágenes públicas. No capturaré tu escritorio, tu micrófono ni otras apps. El análisis local puede tardar más. Puedes detenerlo aquí.')
        box.setStandardButtons(QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        QTimer.singleShot(45000,box,box.reject)
        if box.exec()!=QMessageBox.StandardButton.Yes or not self.isVisible() or not enabled(self.w):return
        c=self.w.controller
        self.frame.hide()
        self.output.setPlainText('Comprobando la emisión y preparando la muestra…')
        event=threading.Event()
        self.w._live_cancel=event
        settings=dict(c.cfg['assistant'])
        def work():
            try:
                return inspect_live(row,c.folder,settings,event,lambda frame:c.emit('live_frame',frame))
            except Exception as error:
                return {'error':'No se completó la muestra · '+type(error).__name__+'. Comprueba el canal y la conexión.'}
        if not c.job('sample_live',work,'live_result'):
            self.w._live_cancel=None
            self.output.setPlainText('Hay otra tarea en curso. Reintenta después.')
        self.buttons()

    def receive(self,kind,data):
        event=getattr(self.w,'_live_cancel',None)
        if kind=='live_result':self.w._live_cancel=None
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
        self.output.setPlainText(data.get('error') or data['name']+' · '+data.get('note','')+'\n'+body)
        if body:
            self.w.controller.request(dict(action='live_sample',**{k:data[k] for k in ('body','observed','name','url')}))

def open_panel(w):
    if not hasattr(w,'live_panel'):w.live_panel=LivePanel(w)
    w.live_panel.open_panel()
