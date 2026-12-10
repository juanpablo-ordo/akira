"""Reference screen composition. Existing operational controls retain their handlers.

The controller only reads confirmed snapshots. It cannot authorize or send orders.
"""
import html,math,time
from datetime import datetime,timezone
from PySide6.QtCore import Qt,QTimer,QPointF,QRectF,QSize
from PySide6.QtGui import QColor,QPainter,QPen,QPainterPath,QLinearGradient
from PySide6.QtWidgets import (QWidget,QFrame,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,
    QPushButton,QTabWidget,QStackedWidget,QTableWidgetItem,QFormLayout,QComboBox,QSizePolicy)
from .studio import card,metric,scroll_page
from .studio_views import table,fill
from .studio_icons import icon
from .studio_palette import palette
from .readable import assistant_activity


def page_widget(window,index):
    page=window.tabs.widget(index)
    return page.widget() if hasattr(page,'widget') else page


def button(text,fn,key='Ajustes'):
    b=QPushButton(text);b.setIcon(icon(key,'#22eff0'));b.setIconSize(QSize(22,22));b.clicked.connect(fn);return b


def replace(window,index,widget):
    old=window.tabs.widget(index);title=window.tabs.tabText(index)
    window.tabs.removeTab(index);window.tabs.insertTab(index,widget,title)
    old.setParent(window);old.hide();window._reference_original.append(old)


def actions_from(widget):return list(widget.findChildren(QPushButton))


def action_row(layout,buttons):
    row=QHBoxLayout();row.setSpacing(7);layout.addLayout(row)
    for b in buttons:row.addWidget(b)
    return row


def tiles_page(window,index,items,extra=None):
    old=window.tabs.widget(index);stack=QStackedWidget();dash=QWidget();outer=QVBoxLayout(dash)
    grid=QGridLayout();grid.setSpacing(14);outer.addLayout(grid,1)
    for i,(name,description,key,fn) in enumerate(items):
        w,l=card();w.setMinimumHeight(145);w.setMaximumHeight(190)
        b=button(name,fn or (lambda checked=False:stack.setCurrentIndex(1)),key)
        b.setProperty('settingsTile',True);b.setMinimumHeight(55);b.setMaximumHeight(65);l.addWidget(b)
        caption=QLabel(description);caption.setWordWrap(True);caption.setAlignment(Qt.AlignmentFlag.AlignTop);caption.setProperty('muted',True);l.addWidget(caption);l.addStretch()
        grid.addWidget(w,i//4,i%4)
    outer.addStretch(1)
    if index==8:outer.addWidget(button('Asistente personal y herramientas',lambda:window.tabs.setCurrentIndex(14),'Chat'))
    detail=QWidget();box=QVBoxLayout(detail);box.setContentsMargins(0,0,0,0)
    back=button('Volver a categorías',lambda:stack.setCurrentIndex(0),'Inicio');back.setMaximumWidth(230);box.addWidget(back)
    window.tabs.removeTab(index);box.addWidget(old,1)
    if extra:
        if hasattr(old,'widget') and old.widget() and old.widget().layout():old.widget().layout().addWidget(extra)
        else:box.addWidget(extra)
    stack.addWidget(dash);stack.addWidget(detail);window.tabs.insertTab(index,stack,'Ajustes' if index==8 else 'Sistema y privacidad')
    return stack


class FinancialPlot(QWidget):
    """Realized deal cash flows. No synthetic equity or assumed trade win rate."""
    def __init__(self,bars=False):
        super().__init__();self.rows=[];self.bars=bars;self.empty_text='Conecta MT5 para consultar el historial del periodo.';self.setMinimumHeight(235);self.currency='';self.colors=palette({})
    def set_report(self,data):
        self.rows=list((data or {}).get("rows",[]))
        self.currency=(data or {}).get("currency","")
        self.empty_text="MT5 no registra ejecuciones para este instrumento y periodo." if data is not None else "Historial pendiente. Revisa la conexión con MT5 y el periodo."
        self.update()
    def set_palette(self,value):self.colors=dict(value);self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);c=self.colors
        if not self.rows:
            p.setPen(QColor(c['muted']));p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,self.empty_text);return
        grouped={}
        for row in sorted(self.rows,key=lambda r:(r['time'],r['ticket'])):
            day=datetime.fromtimestamp(row['time'],timezone.utc).strftime('%d %b');grouped[day]=grouped.get(day,0)+row['net']
        labels=list(grouped);flows=list(grouped.values());values=flows if self.bars else [0.]
        if not self.bars:
            for flow in flows:values.append(values[-1]+flow)
        lo=min(0.,min(values));hi=max(0.,max(values));span=max(hi-lo,1.)
        plot=QRectF(62,20,max(1,self.width()-85),max(1,self.height()-58))
        y=lambda v:plot.bottom()-plot.height()*(v-lo)/span
        for i in range(5):
            v=lo+span*i/4;yy=y(v);p.setPen(QPen(QColor(c['card']),1));p.drawLine(QPointF(plot.left(),yy),QPointF(plot.right(),yy))
            p.setPen(QColor(c['muted']));p.drawText(QRectF(0,yy-10,55,20),Qt.AlignmentFlag.AlignRight,f'{v:,.1f}')
        if self.bars:
            width=plot.width()/max(1,len(values))
            for i,v in enumerate(values):
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(c['green'] if v>=0 else c['red']));p.drawRoundedRect(QRectF(plot.left()+i*width+2,min(y(0),y(v)),max(2,width-4),max(1,abs(y(v)-y(0)))),2,2)
        else:
            path=QPainterPath()
            for i,v in enumerate(values):
                point=QPointF(plot.left()+plot.width()*i/max(1,len(values)-1),y(v))
                if i:path.lineTo(point)
                else:path.moveTo(point)
            area=QPainterPath(path);area.lineTo(plot.right(),plot.bottom());area.lineTo(plot.left(),plot.bottom());area.closeSubpath()
            gradient=QLinearGradient(0,plot.top(),0,plot.bottom());top=QColor(c['secondary']);top.setAlpha(95);bottom=QColor(c['secondary']);bottom.setAlpha(0);gradient.setColorAt(0,top);gradient.setColorAt(1,bottom)
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(gradient);p.drawPath(area);p.setPen(QPen(QColor(c['accent']),2));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(path)
        p.setPen(QColor(c['muted']));step=max(1,math.ceil(len(labels)/7))
        for i in range(0,len(labels),step):p.drawText(QRectF(plot.left()+i*plot.width()/max(1,len(labels))-25,plot.bottom()+10,75,22),Qt.AlignmentFlag.AlignCenter,labels[i])


class ReferenceController:
    def __init__(self,window):
        self.w=window;self.last_financial=None;self.timer=QTimer(window);self.timer.setInterval(1000);self.timer.timeout.connect(self.tick)
        self.account_values={};self.source_values={};self.report_values={};self.performance_values={};self.plots=[]
    def market(self,data,ind,diagnostic):
        if not hasattr(self,'market_detail'):return
        def number(key):
            v=ind.get(key);return f'{v:,.2f}' if isinstance(v,(float,int)) else '—'
        a,b=ind.get('ema21'),ind.get('ema50')
        bias='Alcista' if a is not None and b is not None and a>b else 'Bajista' if a is not None and b is not None and a<b else 'Sin dirección'
        values={'trend':bias+' · '+data.get('frame',''),'rsi':number('rsi14'),'atr':number('atr14'),'volume':number('volume_ratio')+' ×','support':number('support20'),'resistance':number('resistance20'),'vwap':number('vwap20'),'adx':number('adx14_simple')}
        for key,label in self.market_detail.items():label.setText(values.get(key,'—'))
        stamp=ind.get('closed_at');self.market_meta.setText('MT5 · '+data.get('frame','')+' · Última vela cerrada: '+(datetime.fromtimestamp(stamp,timezone.utc).strftime('%d/%m %H:%M UTC') if stamp else '—'))
    def market_clear(self,reason):
        if not hasattr(self,'market_detail'):return
        for label in self.market_detail.values():label.setText('Sin datos vigentes')
        self.market_meta.setText(str(reason))
    def tick(self):
        w=self.w;s=w.snapshot;hidden=w.hide_amounts.isChecked();now=time.time()
        if hasattr(self,'voice_status'):self.voice_status.setText(w.chat_status.text())
        w.flush_terminal()
        visible=w.tabs.tabText(w.tabs.currentIndex())
        if visible in ("Informes","Rendimiento") and w.mt5_connected and w.snapshot.get("account_id"):
            request=(tuple(w.snapshot["account_id"]),int(w.fin_period.currentText()),w.fin_symbol.currentText())
            if w.report_attempt!=request or time.monotonic()-w.report_attempt_at>60:
                if w.report_attempt!=request:w.financial=None
                w.fetch_financial()
        if visible=="Registros" and getattr(self,"last_audit",0)+4<now:
            self.last_audit=now
            w.render_logs()
        if hasattr(self,"report_hint"):
            if not w.mt5_connected:hint="Conecta MT5 para consultar el historial financiero. Puedes exportar el diagnóstico de esta sesión."
            elif "financial" in w.jobs:hint="Leyendo las ejecuciones del periodo en MT5…"
            elif w.financial is not None:hint=f"Historial consultado · {w.fin_period.currentText()} días · {w.fin_symbol.currentText()}."
            else:hint=w.fin_text.toPlainText()[:220] or "Esperando la lectura del historial."
            self.report_hint.setText(hint)
        process=w.runtime.proc
        w.home_summary.setText(assistant_activity(
            w.jobs, w.home_brain.state, w.model_ready, process is not None and process.poll() is None,
            w.runtime.recovery_blocked,
        ))
        w.home_summary.setToolTip(w.runtime_status.text())
        money=lambda value:'••••' if hidden else f'{value:,.2f} {s.get("currency","")}' if isinstance(value,(int,float)) else '—'
        identity=s.get('account_id',[])
        values={'connection':'Conectado' if w.mt5_connected else 'Sin conexión','server':str(identity[1]) if len(identity)>1 and not w.privacy.isChecked() else 'Oculto' if len(identity)>1 else '—','mode':s.get('account_mode','SIN LECTURA'),'sync':str(max(0,int(now-s['time'])))+' s' if s.get('time') else 'Sin lectura'}
        for key,label in self.account_values.items():label.setText(values.get(key,'—'))
        if hasattr(self,'accounts'):
            fill(self.accounts,[[('••••' if w.privacy.isChecked() else str(identity[0])),s.get('account_mode','—'),money(s.get('balance')),money(s.get('equity')),money(s.get('margin_free')),'Autorizada' if w.demo.armed and not w.demo.uncertain else 'Sin autorizar']] if identity else [])
        if hasattr(self,'market_labels'):
            d=s.get('symbols',{}).get(w.symbol.currentText(),{});fresh=0<=now-d.get('tick_time',0)<=10
            for key,label in self.market_labels.items():
                if key=='instrument':label.setText(w.symbol.currentText()+' · '+(w.view_frame.currentText() if w.view_frame.currentText()!='Perfil activo' else d.get('frame','—')))
                elif key=='spread':label.setText(f'{d["ask"]-d["bid"]:,.2f}' if isinstance(d.get('ask'),(int,float)) and isinstance(d.get('bid'),(int,float)) else 'Sin cotización')
                elif key=='fresh':label.setText('Tick vigente' if fresh else 'Sin tick vigente')
                elif key=='source':label.setText('MT5 · '+s.get('account_mode','Desconectado'))
        if hasattr(self,'sources'):
            rows=w.research.snapshot(w.research_symbol.currentText());good=sum(r['status']=='OK' for r in rows.values())
            fill(self.sources,[[name,r['status'],str(round(r.get('age_seconds',0) or 0))+' s' if r.get('age_seconds') is not None else '—',r.get('error','Datos disponibles' if r['status']=='OK' else 'Esperando consulta')] for name,r in rows.items()])
            for key,label in self.source_values.items():
                label.setText(f'{good} / {len(rows)}' if key=='active' else ('Degradado' if good<len(rows) else 'Actualizado') if key=='quality' else (w.liquidations.connection_status() if w.live.isChecked() else 'Detenido') if key=='stream' else w.research_symbol.currentText())
            if hasattr(self,'headlines'):
                news=[];macro=[];calendar=[]
                for name,row in rows.items():
                    if row['status']!='OK':continue
                    data=row.get('data')
                    if isinstance(data,list):
                        for item in data[:8]:
                            if not isinstance(item,dict):continue
                            entry=str(item.get('title',''));stamp=item.get('published') or item.get('indexed_at') or item.get('scheduled')
                            if stamp:entry+='\n'+datetime.fromtimestamp(stamp,timezone.utc).strftime('%d/%m %H:%M UTC')
                            if item.get('url'):entry+='\n'+item['url']
                            (calendar if 'calendar' in name.casefold() else news).append(name+' · '+entry)
                    elif isinstance(data,dict):macro.append(name+'\n'+'\n'.join(str(k)+': '+str(v) for k,v in data.items() if k!='grid'))
                for widget,content,empty in ((self.headlines,news,'Sin titulares verificados. Actualiza fuentes.'),(self.calendar,calendar,'Sin calendario disponible.'),(self.macro,macro,'Sin observaciones macro disponibles.')):
                    text='\n\n'.join(content) or empty
                    if widget.toPlainText()!=text:widget.setPlainText(text)
        if w.financial is not self.last_financial or hidden!=getattr(self,'last_hidden',None):
            self.last_financial=w.financial;self.last_hidden=hidden;data=w.financial or {};summary=data.get('summary',{});currency=data.get('currency','')
            for group in (self.report_values,self.performance_values):
                for key,label in group.items():
                    value=summary.get(key)
                    label.setText('••••' if hidden and key!='deals' else str(value) if key=='deals' and value is not None else f'{value:,.2f} {currency}' if isinstance(value,(int,float)) else '—')
            for plot in self.plots:plot.set_report(None if hidden else w.financial)
            if hasattr(self,'deal_history'):fill(self.deal_history,[[datetime.fromtimestamp(r['time'],timezone.utc).strftime('%d/%m %H:%M'),r['symbol'],'••••' if hidden else r['volume'],'••••' if hidden else f'{r["net"]:,.2f} {currency}'] for r in data.get('rows',[])])
        if hasattr(self,'closed_stats'):
            sample=w.current_experience() if w.mt5_connected else None
            stats=(sample or {}).get('summary',{})
            count=stats.get('n')
            win=stats.get('win_rate')
            factor=stats.get('profit_factor')
            self.closed_scope.setText(
                f"Cierres de AKIRA conciliados con MT5 · últimos {sample['days']} días"
                if sample else "Cierres de AKIRA · esperando historial conciliado de MT5"
            )
            for label,value in zip(self.closed_stats,(
                str(count) if count is not None else '—',
                f'{win:.1%}' if win is not None else '—',
                f'{factor:.2f}' if factor is not None else '—',
            )):
                label.setText('••••' if hidden else value)
    def start(self):self.tick();self.timer.start()


def install_pages(w):
    w._reference_original=[];c=ReferenceController(w);w.reference_controller=c
    # Readable technical summary above the full diagnostic, using identical indicators.
    context_card=w.analysis.parentWidget();context_box=context_card.layout();context_box.removeWidget(w.analysis);market_tabs=QTabWidget();context_box.addWidget(market_tabs,1)
    summary=QWidget();box=QVBoxLayout(summary);c.market_detail={}
    for name,entries in (('Análisis del mercado',[('trend','Medias EMA 21 / 50'),('rsi','RSI 14'),('atr','Volatilidad ATR 14'),('volume','Volumen relativo')]),('Confluencias',[('support','Soporte reciente'),('resistance','Resistencia reciente'),('vwap','VWAP 20'),('adx','Fuerza ADX')])):
        panel,inner=card(name);box.addWidget(panel);form=QFormLayout();inner.addLayout(form)
        for key,text in entries:
            value=QLabel('Esperando datos');value.setWordWrap(True);form.addRow(text,value);c.market_detail[key]=value
    c.market_meta=QLabel('Esperando lectura de MT5');c.market_meta.setWordWrap(True);box.addWidget(c.market_meta);box.addStretch();market_tabs.addTab(scroll_page(summary),'Resumen');market_tabs.addTab(w.analysis,'Detalle')
    # Positions and orders live in Operations. Account remains a connection dashboard.
    old_ops=w.tabs.widget(2);old_account=page_widget(w,3);account_buttons=actions_from(old_account)
    ops=QWidget();outer=QVBoxLayout(ops);tabs=QTabWidget();outer.addWidget(tabs,1)
    for name,widget in (('Posiciones',w.position_table),('Órdenes',w.pending_table)):
        page=QWidget();box=QVBoxLayout(page);box.addWidget(widget,1)
        if name=='Órdenes':
            cancel=next((b for b in account_buttons if b.text().startswith('Retirar pendiente')),None)
            if cancel:box.addWidget(cancel)
        else:
            from PySide6.QtWidgets import QAbstractItemView
            widget.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            widget.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
            action_row(box,[button('Cerrar seleccionadas',lambda:w.close_positions(False),'Detener'),
                            button('Cerrar todas de AKIRA',lambda:w.close_positions(True),'Detener'),
                            button('Gestión de riesgo y runners',lambda:w.open_risk(),'Patrimonio')])
        tabs.addTab(page,name)
    history_page=QWidget();box=QVBoxLayout(history_page);c.deal_history=table(['Fecha UTC','Símbolo','Volumen','Neto confirmado']);box.addWidget(c.deal_history,1);box.addWidget(button('Consultar historial MT5',w.fetch_financial,'Informes'));tabs.addTab(history_page,'Historial')
    strategies=QWidget();box=QVBoxLayout(strategies);box.addWidget(QLabel('Estrategias y ejecución independientes para Bitcoin y oro'))
    action_row(box,[button('Configurar Bitcoin y oro',lambda:w.navigate('Ajustes'),'Ajustes'),button('Revisar oportunidades',w.preview_markets,'Reproducir')]);box.addWidget(w.demo_text,1);box.addWidget(w.demo_choice);box.addWidget(w.idea_detail,1);tabs.addTab(strategies,'Estrategias')
    # Keep every authorization, cost and execution control in its dedicated working tab.
    replace(w,2,ops);tabs.addTab(old_ops,'Motor y ejecución');old_ops.show()
    account=QWidget();box=QVBoxLayout(account);row=QHBoxLayout();box.addLayout(row)
    for key,name in (('connection','Estado de conexión'),('server','Servidor MT5'),('mode','Cuenta detectada'),('sync','Última lectura')):
        cell,value=metric(name);row.addWidget(cell);c.account_values[key]=value
    panel,inner=card('Cuenta vinculada al terminal');box.addWidget(panel,1);c.accounts=table(['Cuenta','Tipo','Balance','Patrimonio','Margen libre','Estado']);inner.addWidget(c.accounts,1)
    action_row(inner,[b for b in account_buttons if not b.text().startswith('Retirar pendiente')]);w.account_summary.hide();replace(w,3,account)
    # Liquidity sources: observed provider status and actual chart widgets.
    sources=QWidget();box=QVBoxLayout(sources);row=QHBoxLayout();box.addLayout(row)
    for key,name in (('active','Fuentes actualizadas'),('symbol','Instrumento'),('quality','Calidad de datos'),('stream','Liquidaciones Bybit')):
        cell,value=metric(name);row.addWidget(cell);c.source_values[key]=value
    panel,inner=card('Proveedores, frescura y disponibilidad');box.addWidget(panel,2);c.sources=table(['Fuente','Estado','Antigüedad','Detalle']);inner.addWidget(c.sources,1)
    charts=QTabWidget();box.addWidget(charts,3)
    for name,widget in (('Profundidad Bybit BTCUSDT',w.depth),('Liquidaciones observadas',w.heat),('Respuesta de proveedores',w.feed),('Eventos de liquidación',w.liq)):charts.addTab(widget,name)
    action_row(box,[button('Actualizar proveedores',w.sources,'Fuentes y liquidez')]);box.addWidget(w.live);replace(w,4,sources)
    # Research: each data type has a readable place instead of one JSON block.
    from PySide6.QtWidgets import QPlainTextEdit
    research=QWidget();box=QVBoxLayout(research);toolbar,inner=card();box.addWidget(toolbar);row=QHBoxLayout();inner.addLayout(row);row.addWidget(QLabel('Instrumento'));row.addWidget(w.research_symbol);row.addStretch();row.addWidget(button('Actualizar fuentes',lambda:w.research.tick(force=True),'Ciclo de análisis'))
    split=QHBoxLayout();box.addLayout(split,1);news_card,inner=card('Ideas, noticias y contexto');split.addWidget(news_card,3);news_tabs=QTabWidget();inner.addWidget(news_tabs,1)
    c.headlines=QPlainTextEdit();c.calendar=QPlainTextEdit();c.macro=QPlainTextEdit()
    for name,widget in (('Noticias',c.headlines),('Macro',c.macro),('Calendario',c.calendar),('Detalle técnico',w.research_text)):
        widget.setReadOnly(True);news_tabs.addTab(widget,name)
    detail,inner=card('Estado de las fuentes');split.addWidget(detail,2);inner.addWidget(w.source_table,1);inner.addWidget(QLabel('CoinGlass · intensidad modelada BTCUSDT'));inner.addWidget(w.model_heat,1);replace(w,5,research)
    # Voice front page: visible call controls; hardware/runtime settings remain available.
    old_voice=w.tabs.widget(7);voice=QWidget();box=QVBoxLayout(voice);row=QHBoxLayout();box.addLayout(row);row.addWidget(w.runtime_status,1);row.addWidget(button('Chat con AKIRA',lambda:w.tabs.setCurrentIndex(6),'Chat'))
    voice_tabs=QTabWidget();box.addWidget(voice_tabs,1);call_page=QWidget();split=QHBoxLayout(call_page);brain_card,inner=card('Cerebro de AKIRA');split.addWidget(brain_card,2);inner.addWidget(w.brain,1);inner.addWidget(w.call_label)
    dialog,inner=card('Conversación natural');split.addWidget(dialog,3);inner.addWidget(QLabel('Habla con AKIRA, consulta el mercado o continúa tu conversación.'));inner.addWidget(w.partial_label);c.voice_status=QLabel(w.chat_status.text());c.voice_status.setWordWrap(True);inner.addWidget(c.voice_status)
    inner.addWidget(button('Hablar con AKIRA',w.start_call,'Llamar'));inner.addWidget(button('Terminar llamada',w.end_call,'Detener'));inner.addWidget(button('Dictar un mensaje',w.listen,'IA y voz'));inner.addWidget(button('Escuchar última respuesta',w.speak,'Reproducir'));inner.addStretch();voice_tabs.addTab(call_page,'Llamada');replace(w,7,voice);voice_tabs.addTab(old_voice,'Voces, dispositivos y motor');old_voice.show()
    audio_tabs=old_voice.findChild(QTabWidget)
    def devices():
        voice_tabs.setCurrentIndex(1)
        if audio_tabs is not None:
            for i in range(audio_tabs.count()):
                if 'voz' in audio_tabs.tabText(i).casefold() or 'audio' in audio_tabs.tabText(i).casefold():
                    audio_tabs.setCurrentIndex(i);break
    audio=QFormLayout()
    inner.insertLayout(3,audio)
    audio.addRow('Micrófono',w.mic_id);audio.addRow('Altavoz',w.speaker_id)
    inner.insertWidget(4,button('Idioma, voz y prueba de audio',devices,'Ajustes'))
    from PySide6.QtMultimedia import QMediaDevices
    w.audio_endpoints=QMediaDevices(w)
    w.audio_endpoints.audioInputsChanged.connect(w.mic_id.refresh)
    w.audio_endpoints.audioOutputsChanged.connect(w.speaker_id.refresh)
    # Settings categories lead to the existing real controls.
    c.settings=tiles_page(w,8,[('Trading','Ejecución, estrategias, riesgo por activo','Operaciones',None),('Mercado','Símbolos, velas e indicadores','Mercado',lambda:w.navigate('Mercado')),('IA y voz','Conversación, voz y modelos','IA y voz',lambda:w.navigate('IA y voz')),('Interfaz','Apariencia, temas y tipografía','Apariencia',lambda:w.navigate('Apariencia')),('Notificaciones','Actividad, eventos y avisos','Notificaciones',w.show_notifications),('Integraciones','MT5, proveedores y credenciales','Fuentes y liquidez',lambda:w.navigate('Sistema y privacidad')),('Rendimiento','Historial y resultados confirmados','Rendimiento',lambda:w.navigate('Rendimiento')),('Avanzado','Sistema, privacidad y actualizaciones','Sistema y privacidad',lambda:w.navigate('Sistema y privacidad'))])
    # Reports use the same confirmed report as Performance. Exports remain actual files.
    old_reports=page_widget(w,9);report_buttons=actions_from(old_reports);update_card=w.update_result.parentWidget()
    reports=QWidget();box=QVBoxLayout(reports);toolbar,inner=card();box.addWidget(toolbar);row=QHBoxLayout();inner.addLayout(row);row.addWidget(QLabel('Periodo (días UTC)'));row.addWidget(w.fin_period);row.addWidget(QLabel('Instrumento'));row.addWidget(w.fin_symbol);row.addWidget(button('Consultar MT5',w.fetch_financial,'Ciclo de análisis'))
    metrics=QHBoxLayout();box.addLayout(metrics)
    for key,name in (('deals','Ejecuciones'),('net','Resultado neto'),('commission','Comisiones'),('realized_flow_drawdown','Descenso realizado')):
        cell,value=metric(name);metrics.addWidget(cell);c.report_values[key]=value
    split=QHBoxLayout();box.addLayout(split,1);plot_card,inner=card('Flujos netos por día · UTC');split.addWidget(plot_card,4);plot=FinancialPlot(True);inner.addWidget(plot,1);c.plots.append(plot)
    export,inner=card('Exportar informes');split.addWidget(export,1)
    for text,fn in (('Excel financiero',w.financial_xlsx),('PDF financiero',w.financial_pdf),('Diagnóstico XLSX',w.export_xlsx),('Diagnóstico PDF',w.export_pdf)):inner.addWidget(button(text,fn,'Informes'))
    inner.addStretch();replace(w,9,reports)
    old_performance=w.tabs.widget(10);performance=QWidget();box=QVBoxLayout(performance);metrics=QHBoxLayout();box.addLayout(metrics)
    for key,name in (('net','Neto realizado'),('deals','Ejecuciones'),('commission','Comisiones'),('realized_flow_drawdown','Descenso realizado')):
        cell,value=metric(name);metrics.addWidget(cell);c.performance_values[key]=value
    tabs=QTabWidget();box.addWidget(tabs,1);curve=QWidget();inner=QVBoxLayout(curve)
    c.closed_scope=QLabel();inner.addWidget(c.closed_scope)
    trade_metrics=QHBoxLayout();inner.addLayout(trade_metrics);c.closed_stats=[]
    for name in ('Operaciones cerradas','Acierto histórico','Factor de beneficio (R)'):
        cell,value=metric(name);trade_metrics.addWidget(cell);c.closed_stats.append(value)
    c.closed_stats[1].setToolTip('Porcentaje de posiciones de AKIRA cerradas con resultado neto positivo, incluidos costes.')
    c.closed_stats[2].setToolTip('Suma de resultados positivos en unidades de riesgo inicial dividida por las pérdidas en esas unidades. Requiere al menos una pérdida.')
    inner.addWidget(QLabel('Resultado neto acumulado · flujos realizados confirmados por MT5'))
    plot=FinancialPlot();inner.addWidget(plot,1);c.plots.append(plot)
    action_row(inner,[button('Actualizar periodo de Informes',w.fetch_financial,'Ciclo de análisis'),button('Elegir periodo',lambda:w.navigate('Informes'),'Informes'),button('Consultar cierres de AKIRA',w.learn_trades,'Rendimiento')])
    tabs.addTab(curve,'Evolución');replace(w,10,performance);tabs.addTab(old_performance,'Detalle y aprendizaje');old_performance.show()
    # System categories, with the updater now in the system section.
    tiles_page(w,12,[('Seguridad','PIN, credenciales cifradas y acceso','Sistema y privacidad',None),('Datos y caché','Configuración, respaldos e historial','Cuenta MT5',None),('Privacidad','Identificadores, importes y contexto IA','Sistema y privacidad',None),('Integraciones','Proveedores, Windows y herramientas','Fuentes y liquidez',None),('Actualizaciones','Instalación verificada y recuperación','Ciclo de análisis',None),('Sistema','Región, recursos y mantenimiento','Ajustes',None)],extra=update_card)
    # Appearance: themes and a compact palette above clear control groups.
    appearance=w.appearance;old_layout=appearance.layout()
    while old_layout.count():
        item=old_layout.takeAt(0)
        if item.widget():item.widget().hide()
        if item.layout():
            for i in range(item.layout().count()):
                widget=item.layout().itemAt(i).widget()
                if widget:widget.hide()
    top,inner=card('Personalización avanzada de AKIRA');old_layout.addWidget(top);row=QHBoxLayout();inner.addLayout(row)
    for name in ('Aqua Neon','Cyber Purple','Deep Cyan','Solar Gold','Clean Dark'):
        b=button(name,lambda checked=False,n=name:appearance.theme.setCurrentText(n),'Apariencia');b.setMinimumHeight(45);row.addWidget(b)
    row=QHBoxLayout();inner.addLayout(row);row.addWidget(QLabel('Paleta de colores'))
    for key,b in appearance.color_buttons.items():b.setProperty('swatch',True);b.setFixedSize(27,27);b.setToolTip(key);row.addWidget(b)
    appearance.update_colors()
    row.addStretch();panels=QHBoxLayout();old_layout.addLayout(panels,1)
    themes,inner=card('Estilo, fondo y tipografía');panels.addWidget(themes,3);form=QFormLayout();inner.addLayout(form)
    for text,control in (('Tema',appearance.theme),('Textura',appearance.texture),('Tipografía',appearance.font),('Tamaño',appearance.font_size),('Brillo',appearance.glow),('Densidad',appearance.density),('Encuadre',appearance.fit),('Visibilidad del fondo',appearance.media_opacity)):form.addRow(text,control)
    inner.addWidget(appearance.background);inner.addWidget(appearance.media_enabled);inner.addWidget(appearance.media_label)
    action_row(inner,[button('Imagen / video / GIF',lambda:appearance.choose_background('Fondos (*.png *.jpg *.jpeg *.webp *.bmp *.mp4 *.mov *.webm *.mkv *.gif)'),'Adjuntar'),button('Quitar fondo',appearance.clear_background,'Cerrar')]);inner.addWidget(appearance.preset);action_row(inner,[button('Guardar preset',appearance.save_preset,'Informes'),button('Cargar',appearance.load_preset,'Reproducir'),button('Restablecer',appearance.reset,'Ciclo de análisis')])
    brain,inner=card('Cerebro procedural y gestos');panels.addWidget(brain,3);inner.addWidget(appearance.preview,1);form=QFormLayout();inner.addLayout(form)
    for text,control in (('Forma',appearance.avatar_shape),('Expresión',appearance.state),('Intensidad',appearance.motion),('Velocidad',appearance.speed),('Fluidez',appearance.fps)):form.addRow(text,control)
    inner.addWidget(appearance.auto);inner.addWidget(appearance.learn);inner.addWidget(appearance.library_info);inner.addWidget(appearance.library);action_row(inner,[button('Reproducir gesto',appearance.play_saved,'Reproducir'),button('Crear variación',appearance.generate,'IA y voz')])
    from .workspace_views import add_operator_views
    add_operator_views(w,c,button)
    c.start()
