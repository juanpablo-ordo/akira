import sys,os,time,json,html,tempfile
from pathlib import Path
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import Qt,QTimer,QPointF,QRectF,Signal,QLockFile
from PySide6.QtGui import QPainter,QColor,QPen,QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QPushButton,QCheckBox,QDoubleSpinBox,QComboBox,QTabWidget,QPlainTextEdit,QLineEdit,QFileDialog,QMessageBox,QSystemTrayIcon,QMenu,QStyle,QScrollArea,QColorDialog,QTableWidget,QTableWidgetItem,QHeaderView,QInputDialog,QButtonGroup,QGridLayout)
from akira import VERSION
from akira.core import Core,SYMBOLS,FRAMES
from akira.diagnostics_ui import explain
from akira.store import Store
from akira.broker import market_snapshot,research_history,tick_history
from akira.tick_lab import replay_ticks
from akira.correlations import report as correlation_report
from akira.analytics import extra,replay
from akira.market import candidate
from akira.feeds import book,news,Liquidations
from akira.assistant import local_chat,diagnostics as inference_diagnostics
from akira.attachments import extract as extract_attachment
from akira.voice import Voice
from akira.report import excel,financial_excel
from akira.performance import report as financial_report,filter_report,daily_report
from akira.credentials import load as load_credentials,set_value as save_credential,KEYS
from akira.trade_learning import learn,experience_for
from akira.adaptive import context_for
from akira.demo import DemoGateway
from akira.model_control import LocalModel
from akira.model_benchmark import compare as compare_models
from akira.review import request_review
from akira.strategies import proposals,CATALOG
from akira.autopilot import Autopilot
from akira.activity import preview as market_preview,format_event
from akira.protection import manage
from akira.liquidity_map import realized_grid
from akira.learning_lab import walk_forward,rolling_study
from akira.neural_voice import NeuralVoice
from akira.speech_engine import SpeechEngine,VOICES
from akira.conversations import Conversations
from akira.channel import check as check_channel,download as download_channel
from akira.upgrade import stage as stage_upgrade,launch_verified
from akira.reconciliation import maintain,cancel_owned,cancel_all_owned
from akira.call import Call
from akira.duplex_call import DuplexCall
from akira.chart_series import series
from akira.chart_labels import axis_label
from akira.audio_devices import DevicePicker
from akira.decision import ranked
from akira.multi_frame import multi_ranked,data_for
from akira.research_replay import stress
from akira.research_hub import ResearchHub,event_guard
from akira.brain_widget import Brain
from akira.gestures import GestureLibrary
from akira.studio import Surface,Appearance,card,metric,scroll_page,style as studio_style,install_shell,install_brand,compact_actions,compact_fields
from akira.readable import readable,friendly_error,value as display_value
from akira.connectivity import configure_terminal,network_probe
from akira.studio_views import ChatView,Sparkline,table as studio_table,fill as fill_table,event_category
from akira.personal_tools import Agenda,Home,intent as personal_intent,endpoint as home_endpoint,entity as home_entity
from collections import deque
from akira.credentials import get as credential
from akira.studio_palette import normalize,palette,PRESETS
from akira.responsive import ResponsiveGrid
from akira.studio_icons import icon as navigation_icon
from akira.desktop_tools import open_application,pin_hash,verify_pin,redact,startup,APP_NAMES
from akira.document_reader import passages
from akira.hardware import detect as detect_hardware,select_model,telemetry
from akira.web_research import search as web_search,evidence as web_evidence
from akira.connected_assistant import PendingMessage,connected_answer
from akira.model_catalog import download_gemma,NAME as GEMMA_NAME
from akira.commands import parse as parse_command
from akira.knowledge import recall
from akira.media_input import image_data,video_samples
from akira.profile_import import read_profiles
from akira.report_compare import snapshot as report_snapshot,compare as compare_reports
from akira.desktop_packages import install_wheel
from akira.article_text import read as read_article
from akira.upgrade import backup as local_backup

def chat_action(window,name,fn,key):
    button=QPushButton();button.setIcon(navigation_icon(key,palette(window.options.get("studio",{}))["accent"]))
    button.setToolTip(name);button.setAccessibleName(name);button.setFixedSize(42,38);button.clicked.connect(fn)
    return button

def dump(x):return readable(x)
def section(layout,title,description=""):
    panel,box=card(title);layout.addWidget(panel)
    if description:
        text=QLabel(description);text.setWordWrap(True);text.setProperty("muted",True);box.addWidget(text)
    return box

class Chart(QWidget):
    def __init__(self):
        super().__init__(); self.bars=[]; self.frame='M30'; self.mode='Precio';self.digits=2; self.values={};self.cache_key=None;self.visible_bars=80;self.levels=[];self.palette_colors=palette({});self.empty_reason="Esperando la lectura de MetaTrader 5";self.setMinimumHeight(230);self.display_zone='UTC';self.quote=None;self.quote_time=0
    def set_data(self,bars,frame,mode):
        key=(frame,tuple(bars[-130:]),mode)
        if self.cache_key!=key:
            self.cache_key=key;self.bars=bars[-130:];self.frame=frame;self.mode=mode
            keys=("ema21","ema50","sma20","bollinger_upper","bollinger_lower","vwap20","support20","resistance20") if mode=="Precio" else (mode,)
            self.values=series(self.bars,frame,keys) if self.bars and mode!="Volumen" else {}
        self.update()
    def set_palette(self,colors):self.palette_colors=dict(colors);self.update()
    def wheelEvent(self,event):
        self.visible_bars=max(20,min(130,self.visible_bars+(-10 if event.angleDelta().y()>0 else 10)));self.update();event.accept()
    def set_levels(self,levels):self.levels=levels;self.update()
    def set_quote(self,value,stamp):self.quote=value;self.quote_time=stamp;self.update()
    def paintEvent(self,event):
        p=QPainter(self); p.fillRect(self.rect(),QColor(self.palette_colors["bg"]))
        bars=self.bars[-self.visible_bars:]
        if not bars:
            p.setPen(QColor("#a8c7d8")); p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,self.empty_reason);return
        overlays=self.values
        if self.mode=="Volumen":overlays={"Volumen":[b.v for b in self.bars]}
        vals=[v for seq in overlays.values() for v in seq[-self.visible_bars:] if v is not None]
        if self.mode=="Precio":vals += [v for b in bars for v in (b.l,b.h)]
        if not vals:
            p.setPen(QColor(self.palette_colors["muted"]))
            p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,"MT5 devolvió "+str(len(bars))+" velas. El indicador aún necesita historial.")
            return
        low,high=min(vals),max(vals)
        if self.mode in ("rsi14","adx14_simple"):low,high=0,100
        elif self.mode in ("macd","Volumen","atr14"):low=min(low,0);high=max(high,0)
        rng=max(high-low,1e-9);left=8;right=max(left+1,self.width()-max(85,p.fontMetrics().horizontalAdvance(axis_label(high,self.mode,self.digits))+12));top=24;volume_height=min(76,int(self.height()*.17)) if self.mode=='Precio' else 0;bottom=max(top+1,self.height()-30-volume_height)
        def y(v):return bottom-(v-low)/rng*(bottom-top)
        step=max(1,(right-left)/len(bars))
        for frac in (0,.25,.5,.75,1):
            p.setPen(QPen(QColor("#294459"),1));yy=top+(bottom-top)*frac;p.drawLine(QPointF(left,yy),QPointF(right,yy))
            p.setPen(QColor("#a8c7d8"));p.drawText(right+3,int(yy)+4,axis_label(high-frac*rng,self.mode,self.digits))
        if self.mode=="Precio":
            for i,b in enumerate(bars):
                x=left+step*(i+.5);color=QColor(self.palette_colors["green"] if b.c>=b.o else self.palette_colors["red"])
                p.setPen(QPen(color,1));p.drawLine(QPointF(x,y(b.h)),QPointF(x,y(b.l)))
                p.fillRect(QRectF(x-step*.32,min(y(b.o),y(b.c)),step*.64,max(1,abs(y(b.o)-y(b.c)))),color)
        colors=(self.palette_colors["accent"],self.palette_colors["secondary"],"#c29dff","#9ad7ce","#9ad7ce","#ff9cbb","#8ccf7e","#eb8b78")
        for n,(name,seq) in enumerate(overlays.items()):
            color=QColor(colors[n%len(colors)]);p.setPen(QPen(color,1.3));prev=None
            for i,v in enumerate(seq[-self.visible_bars:]):
                if v is None:prev=None;continue
                cur=QPointF(left+step*(i+.5),y(v))
                if self.mode=="Volumen":p.fillRect(QRectF(cur.x()-step*.3,cur.y(),step*.6,max(1,bottom-cur.y())),color)
                elif prev is not None:p.drawLine(prev,cur)
                prev=cur
        if self.mode=="Precio":
            for label,value,color in self.levels:
                if low<=value<=high:
                    yy=y(value);pen=QPen(QColor(color),1);pen.setStyle(Qt.PenStyle.DashLine);p.setPen(pen);p.drawLine(QPointF(left,yy),QPointF(right,yy));p.drawText(left+3,int(yy)-2,label)
            volume_top=bottom+8;volume_bottom=self.height()-27;maximum=max([b.v for b in bars]+[1])
            for i,b in enumerate(bars):
                color=QColor(self.palette_colors['green'] if b.c>=b.o else self.palette_colors['red']);color.setAlpha(140);height=max(1,(volume_bottom-volume_top)*b.v/maximum)
                p.fillRect(QRectF(left+step*(i+.15),volume_bottom-height,step*.7,height),color)
            if isinstance(self.quote,(int,float)) and low<=self.quote<=high:
                color=QColor(self.palette_colors['green'] if 0<=time.time()-self.quote_time<=10 else self.palette_colors['muted']);yy=y(self.quote);pen=QPen(color,1);pen.setStyle(Qt.PenStyle.DashLine);p.setPen(pen);p.drawLine(QPointF(left,yy),QPointF(right,yy));p.fillRect(QRectF(right,yy-10,self.width()-right,21),color);p.setPen(QColor(self.palette_colors['bg']));p.drawText(right+3,int(yy)+5,axis_label(self.quote,'Precio',self.digits))
            labels={'ema21':'EMA 21','ema50':'EMA 50','sma20':'SMA 20','bollinger_upper':'Bollinger (20, 2)','vwap20':'VWAP 20','support20':'S/R automáticos'}
            p.fillRect(QRectF(left+2,top+3,165,128),QColor(1,10,18,205));row=0
            for i,(key,seq) in enumerate(overlays.items()):
                if key not in labels:continue
                value=next((x for x in reversed(seq) if x is not None),None);yy=top+17+row*19;color=QColor(colors[i%len(colors)]);p.setPen(QPen(color,3));p.drawLine(left+7,yy-3,left+20,yy-3);p.setPen(QColor(self.palette_colors['text']));p.drawText(left+26,yy,labels[key]);p.setPen(color)
                if value is not None and key not in ('support20','bollinger_upper'):p.drawText(left+82,yy,axis_label(value,'Precio',self.digits))
                row+=1
        from datetime import datetime
        from zoneinfo import ZoneInfo
        p.setPen(QColor(self.palette_colors['muted']))
        for i in range(6):
            index=round((len(bars)-1)*i/5);label=datetime.fromtimestamp(bars[index].opened,ZoneInfo(self.display_zone)).strftime('%d %b' if i%2==0 else '%H:%M');x=left+step*(index+.5);p.drawText(QRectF(max(left,min(right-60,x-30)),self.height()-24,60,22),Qt.AlignmentFlag.AlignCenter,label)
        p.setPen(QColor("#c7e3f2"));p.drawText(left,15,self.mode+" · "+self.frame+" · MT5, velas cerradas · rueda: zoom")

class Depth(QWidget):
    def __init__(self):
        super().__init__();self.data=None;self.setMinimumHeight(160)
    def paintEvent(self,e):
        p=QPainter(self);p.fillRect(self.rect(),QColor("#091524"))
        if not self.data:
            p.setPen(QColor("#a8c7d8"));p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,"Profundidad no disponible");return
        rows=sorted([(a,b,"#32b8a0") for a,b in self.data["bids"]]+[(a,b,"#de667a") for a,b in self.data["asks"]],reverse=True)
        m=max([q for _,q,_ in rows]+[1]);h=self.height()/max(1,len(rows))
        for i,(price,q,color) in enumerate(rows):
            p.fillRect(QRectF(100,i*h,(self.width()-105)*q/m,max(1,h-.4)),QColor(color))
            if i%max(1,len(rows)//10)==0:
                p.setPen(QColor("#bcd8e8"));p.drawText(4,int(i*h)+11,f"{price:.2f}")

class Heat(QWidget):
    def __init__(self):
        super().__init__();self.data={};self.setMinimumHeight(130)
    def paintEvent(self,e):
        p=QPainter(self);p.fillRect(self.rect(),QColor("#091524"));grid=self.data.get("grid",[])
        if not grid:
            p.setPen(QColor("#a8c7d8"));p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,"Sin eventos observados en la ventana");return
        maximum=max(max(row) for row in grid) or 1
        cw=(self.width()-72)/len(grid[0]);ch=(self.height()-16)/len(grid)
        for r,row in enumerate(grid):
            for c,value in enumerate(row):
                if value:
                    alpha=int(50+205*(value/maximum)**.35);color=QColor(246,198,93,alpha)
                    p.fillRect(QRectF(c*cw,(len(grid)-1-r)*ch,cw,ch),color)
        p.setPen(QColor("#a8c7d8"));p.drawText(self.width()-70,12,f'{self.data["high"]:.1f}')
        p.drawText(self.width()-70,self.height()-16,f'{self.data["low"]:.1f}')
        p.drawText(2,self.height()-2,"-"+str(self.data.get("minutes",60))+" min");p.drawText(self.width()-115,self.height()-2,"Ahora")

class Window(QMainWindow):
    call_state=Signal(str)
    call_turn=Signal(str,str,str)
    speech_partial=Signal(str)
    audio_level=Signal(float)
    market_activity=Signal(object)
    def __init__(self,root):
        super().__init__();self.store=Store(root);self.core,self.options=self.store.load()
        try:configure_terminal(self.options.get("mt5_terminal",""))
        except ValueError:self.options.pop("mt5_terminal",None)
        if not self.options.get("studio_054_migrated"):
            pref=normalize(self.options.get("studio",{}));pref["font"]="Rajdhani";pref["font_size"]=16;self.options["studio"]=pref;self.options["studio_054_migrated"]=True
        if not self.options.get('reference_052_migrated'):
            self.options['studio_before_reference']=self.options.get('studio',{})
            pref=normalize(self.options.get('studio',{}));pref.update(theme='Aqua Neon',texture='Ninguna',font_size=15)
            self.options['studio']=pref;self.options['reference_052_migrated']=True
        self.model_ready=False;self.mt5_connected=False;self.connection_badge=QLabel("MT5: esperando conexión");self.connection_badge.setWordWrap(True);self.internet_badge=QLabel("Internet: verificando");self.internet_badge.setWordWrap(True)
        try:load_credentials(root)
        except Exception:QMessageBox.warning(self,"Credenciales","No se pudo abrir el vault local; no se sobrescribirá automáticamente.")
        self.demo=DemoGateway(self.core,self.store);self.auto=Autopilot(self.core,self.demo,self.store);self.runtime=LocalModel();self.demo_proposals=[];self.idea_details={};self.pool=ThreadPoolExecutor(max_workers=3);self.trade_pool=ThreadPoolExecutor(max_workers=2,thread_name_prefix='mt5');self.protect_pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='protect');self.ai_pool=ThreadPoolExecutor(max_workers=2,thread_name_prefix='ai');self.auto_pool=ThreadPoolExecutor(max_workers=2,thread_name_prefix='auto');self.jobs={};self.snapshot={};self.history=[];self.liquidations=Liquidations();self.voice=Voice();self.neural=NeuralVoice();self.speech=SpeechEngine();self.conversations=Conversations(root);self.agenda=Agenda(root);self.terminal_pending=deque(maxlen=800);self.activity_rows=deque(maxlen=400);self.notice_rows=deque(maxlen=40);self.agenda_notified=set();self.day_scope=None;self.day_checked=0;self.attachment=None;self.history=list(self.conversations.turns);self.call=None;self.research=ResearchHub();self.updating=False;self.staged_upgrade=None;self.financial=None;self.report_attempt=None;self.report_attempt_at=0.;self.experience=None;self.experience_at=0;self.experience_requested=0;self.macro_cache=None;self.macro_at=0;self.macro_requested=0
        self.setWindowTitle("AKIRA");self.setWindowIcon(QApplication.instance().windowIcon());self.resize(1440,740);self.setMinimumSize(900,620);self.gestures=GestureLibrary(root)
        base=Surface();self.studio_surface=base;base.set_media_root(self.store.root);self.setCentralWidget(base);layout=QVBoxLayout(base);layout.setContentsMargins(9,8,9,8);layout.setSpacing(7)
        title=QLabel("AKIRA  /  0.5.2    •    NÚCLEO NUEVO");title.setStyleSheet("font-size:25px;font-weight:700;color:#6ee7ed")
        layout.addWidget(title);layout.addWidget(QLabel("MT5 • Detección automática DEMO / REAL · autorización por cuenta"))
        self.brand_title=title
        self.account_label=QLabel("MT5: sin lectura · no autorizado");layout.addWidget(self.account_label)
        self.status=QLabel("Preparado");self.status.setWordWrap(True);layout.addWidget(self.status)
        self.tabs=QTabWidget();layout.addWidget(self.tabs)
        a=QWidget();l=QVBoxLayout(a);l.setContentsMargins(3,3,3,3);l.setSpacing(8)
        r=ResponsiveGrid();l.addWidget(r);self.home_metrics={};self.day_net_text="—"
        self.hide_amounts=QCheckBox("Ocultar importes de Inicio y Cuenta");self.hide_amounts.setChecked(self.options.get("hide_amounts",False));self.hide_amounts.toggled.connect(self.toggle_amounts)
        for key,label in (("balance","Balance"),("equity","Patrimonio"),("floating","Flotante"),("day_net","P/L del día"),("limit","Riesgo reservado / límite"),("cycle","Ciclo de análisis")):
            w,value=metric(label);r.addWidget(w);self.home_metrics[key]=value
        l.addWidget(self.hide_amounts)
        r=QHBoxLayout();l.addLayout(r,3);brain_card,brain_box=card("AKIRA  ·  AI TRADING ENGINE");r.addWidget(brain_card,5)
        self.home_brain=Brain(self.gestures);self.home_brain.setMinimumHeight(280);brain_box.addWidget(self.home_brain,1);self.home_summary=QLabel("Sin conexión MT5");self.home_summary.setWordWrap(True);brain_box.addWidget(self.home_summary)
        activity_card,activity_box=card("Actividad en tiempo real");r.addWidget(activity_card,5);self.activity_filter=QComboBox();self.activity_filter.addItems(["Todo","Análisis","Fuentes","Inteligencia","Ejecución","Diagnóstico"]);activity_box.addWidget(self.activity_filter);self.activity_filter.currentTextChanged.connect(self.refresh_activity_view)
        self.home_activity=studio_table(["Hora","Área","Actividad"]);self.home_activity.setMinimumHeight(240);self.home_activity.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.ResizeToContents);self.home_activity.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.ResizeToContents);activity_box.addWidget(self.home_activity,1)
        actions,actions_box=card("Acciones rápidas");r.addWidget(actions,2)
        self.home_auto=QCheckBox("Piloto automático");self.home_auto.setToolTip("Utiliza la misma autorización y límites que Operaciones");actions_box.addWidget(self.home_auto)
        for name,fn in (("Nueva revisión",self.request_market_review),("Pausar entradas",lambda:self.pause.setChecked(True)),("Detener nuevas entradas",self.emergency_pause),("Gestión de riesgo",lambda:self.open_risk()),("Ver informes",lambda:self.navigate("Informes")),("Ir a registros",lambda:self.open_terminal()),("Personalizar",lambda:self.navigate("Apariencia"))):
            b=QPushButton(name);b.clicked.connect(fn);actions_box.addWidget(b)
            if name=="Detener nuevas entradas":b.setProperty("emergency",True)
        self.home_alerts=QLabel("Sin alertas registradas");self.home_alerts.setWordWrap(True);actions_box.addWidget(QLabel("Alertas y notificaciones"));actions_box.addWidget(self.home_alerts);actions_box.addStretch()
        r=QHBoxLayout();l.addLayout(r,1);self.home_prices={};self.home_charts={}
        for symbol in SYMBOLS:
            w,box=card();r.addWidget(w,1);heading=QHBoxLayout();box.addLayout(heading);symbol_icon=QLabel();symbol_icon.setPixmap(navigation_icon(symbol,"#f7931a" if symbol=="BTCUSDm" else "#ffd34f").pixmap(30,30));heading.addWidget(symbol_icon);symbol_name=QLabel(symbol+" · MT5");symbol_name.setProperty("sectionTitle",True);heading.addWidget(symbol_name,1)
            price_row=QHBoxLayout();box.addLayout(price_row);value=QLabel("Sin cotización");value.setProperty("metric",True);value.setWordWrap(True);price_row.addWidget(value,1);self.home_prices[symbol]=value
            chart=Sparkline();chart.asset=symbol;price_row.addWidget(chart,2);self.home_charts[symbol]=chart
        self.home_markets=QPlainTextEdit();self.home_markets.setReadOnly(True);self.home_markets.setMaximumHeight(100);self.home_markets.hide()
        self.tabs.addTab(scroll_page(a),"Inicio")
        self.analysis=QPlainTextEdit();self.analysis.setReadOnly(True)
        a=QWidget();l=QVBoxLayout(a);l.setContentsMargins(3,3,3,3)
        toolbar,tools=card("Instrumento · Temporalidad · Indicadores");l.addWidget(toolbar)
        r=QHBoxLayout();tools.addLayout(r);self.symbol=QComboBox();self.symbol.addItems(SYMBOLS);r.addWidget(self.symbol)
        self.view_frame=QComboBox();self.view_frame.addItems(["Perfil activo",*FRAMES]);self.view_frame.setCurrentText("H1");self.view_frame.hide();frames_group=QButtonGroup(self);frames_group.setExclusive(True)
        for frame in ("Perfil activo",*FRAMES):
            b=QPushButton("Perfil" if frame=="Perfil activo" else frame);b.setCheckable(True);b.setChecked(frame==self.view_frame.currentText());frames_group.addButton(b);b.clicked.connect(lambda checked=False,f=frame:self.view_frame.setCurrentText(f));r.addWidget(b)
        self.chart_mode=QComboBox();self.chart_mode.addItems(["Precio","rsi14","macd","atr14","adx14_simple","volume_ratio","Volumen"]);self.chart_mode.hide();modes=QButtonGroup(self);modes.setExclusive(True)
        for key,name in (("Precio","Precio"),("rsi14","RSI"),("macd","MACD"),("atr14","ATR"),("adx14_simple","ADX"),("volume_ratio","Vol. rel."),("Volumen","Volumen")):
            b=QPushButton(name);b.setCheckable(True);b.setChecked(key=="Precio");modes.addButton(b);b.clicked.connect(lambda checked=False,k=key:self.chart_mode.setCurrentText(k));r.addWidget(b)
        b=QPushButton("Apariencia");b.clicked.connect(lambda:self.navigate("Apariencia"));r.addWidget(b)
        r=QHBoxLayout();l.addLayout(r,1)
        graph,graphbox=card("Gráfico · Velas cerradas de MT5");r.addWidget(graph,7);self.chart=Chart();self.detached_chart=None;self.detached_window=None;self.chart.setMinimumHeight(360);graphbox.addWidget(self.chart,1)
        graphbox.addWidget(QLabel("EMA21 / EMA50 · SMA20 · Bollinger · VWAP · S/R · rueda para zoom"))
        context,contextbox=card("Análisis del mercado");r.addWidget(context,3);contextbox.addWidget(self.analysis,1)
        bar,barbox=card("Herramientas de investigación");l.addWidget(bar);r=QHBoxLayout();barbox.addLayout(r)
        for name,fn in (("Leer MT5",self.refresh),("Replay velas",self.do_replay),("Replay ticks",self.tick_study),("Fuera de muestra",self.study),("Estrés de costes",self.stress_study),("Correlaciones macro",self.correlations),("Otro monitor",self.detach_market)):
            b=QPushButton(name);b.clicked.connect(fn);r.addWidget(b)
        self.symbol.currentTextChanged.connect(self.render);self.chart_mode.currentTextChanged.connect(self.render);self.view_frame.currentTextChanged.connect(self.render)
        self.tabs.addTab(scroll_page(a),"Mercado")
        a=QWidget();outer=QVBoxLayout(a);l=section(outer,"01 · Actividad del motor","AKIRA busca compras y ventas. Una candidata no es una orden confirmada. REAL requiere autorización de la cuenta.")
        l.addWidget(QLabel("Actividad en directo · eventos reales del motor, no pensamiento simulado"))
        self.activity_text=QPlainTextEdit();self.activity_text.setReadOnly(True);self.activity_text.document().setMaximumBlockCount(600);self.activity_text.setMaximumHeight(200);l.addWidget(self.activity_text);self.activity_sources={};self.market_activity.connect(self.show_activity)
        b=QPushButton("Vista previa BTC + oro (no envía órdenes)");b.clicked.connect(self.preview_markets);l.addWidget(b)
        l=section(outer,"02 · Oportunidades y motivos","Entrada: precio propuesto. Stop loss: nivel de salida por riesgo. Take profit: objetivo, no una promesa de beneficio.")
        self.demo_text=QPlainTextEdit();self.demo_text.setReadOnly(True);self.demo_text.setMinimumHeight(180);l.addWidget(self.demo_text)
        self.demo_choice=QComboBox();l.addWidget(self.demo_choice)
        self.idea_detail=QPlainTextEdit();self.idea_detail.setReadOnly(True);self.idea_detail.setMaximumHeight(180);l.addWidget(self.idea_detail);self.demo_choice.currentIndexChanged.connect(self.show_idea)
        b=QPushButton("Revisar candidata seleccionada (sin enviar)");b.clicked.connect(self.review_selected);l.addWidget(b)
        b=QPushButton("Biblioteca de estrategias");b.clicked.connect(lambda:self.idea_detail.setPlainText(dump(CATALOG)));l.addWidget(b)
        l=section(outer,"03 · Costes, autorización y ejecución","El piloto automático no se autoriza solo por conectarse a MT5.")
        self.demo_commission=QDoubleSpinBox();self.demo_commission.setRange(0,10000);self.demo_commission.setValue(float(self.options.get("commission",0)));self.demo_commission.setSuffix(" USD/lote");l.addWidget(QLabel("Comisión ida/vuelta estimada (verificar con broker)"));l.addWidget(self.demo_commission)
        self.demo_slip=QDoubleSpinBox();self.demo_slip.setRange(1,10000);self.demo_slip.setValue(float(self.options.get("slip",10)));l.addWidget(QLabel("Deslizamiento presupuestado en points"));l.addWidget(self.demo_slip)
        b=QPushButton("Guardar costes (pausar entradas)");b.clicked.connect(self.apply_costs);l.addWidget(b)
        for name,fn in (("Preparar candidatos",self.prepare_demo),("Autorizar cuenta MT5",self.arm_demo),("Revisar y enviar a MT5",self.send_demo),("Desautorizar cuenta",self.disarm_demo)):
            b=QPushButton(name);b.clicked.connect(fn);l.addWidget(b)
        self.auto_switch=QCheckBox("Piloto automático (cuenta autorizada, riesgo compartido)")
        self.auto_switch.toggled.connect(self.toggle_auto);l.addWidget(self.auto_switch)
        self.auto_switch.toggled.connect(lambda _:self.sync_home_auto());self.home_auto.toggled.connect(self.auto_switch.setChecked)
        self.tabs.addTab(scroll_page(a),"Operaciones")
        a=QWidget();outer=QVBoxLayout(a);l=section(outer,"01 · Conexión con MetaTrader 5","Se utiliza la cuenta abierta en el terminal. Conectarse no autoriza operaciones reales.")
        self.account_summary=QLabel("Sin lectura MT5");self.account_summary.setWordWrap(True);l.addWidget(self.account_summary)
        r=QHBoxLayout();l.addLayout(r)
        for name,fn in (("Conectar / actualizar MT5",self.refresh),("Seleccionar terminal MT5",self.choose_terminal),("Abrir terminal seleccionado",self.open_terminal),("Detección automática",self.reset_terminal)):
            b=QPushButton(name);b.clicked.connect(fn);r.addWidget(b)
        l=section(outer,"02 · Posiciones confirmadas","Operaciones abiertas según el bróker, no candidatas de AKIRA.")
        self.position_table=QTableWidget(0,7);self.position_table.setHorizontalHeaderLabels(["Símbolo","Ticket","Lote","Entrada","SL","TP","P/L"]);l.addWidget(QLabel("Posiciones confirmadas"));l.addWidget(self.position_table)
        l=section(outer,"03 · Órdenes pendientes confirmadas","Esperan un precio de activación. Pueden ejecutarse aunque AKIRA esté pausada.")
        self.pending_table=QTableWidget(0,6);self.pending_table.setHorizontalHeaderLabels(["Símbolo","Ticket","Lote","Entrada","SL","TP"]);l.addWidget(QLabel("Pendientes confirmadas"));l.addWidget(self.pending_table)
        for table in (self.position_table,self.pending_table):table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers);table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        b=QPushButton("Retirar pendiente propia seleccionada");b.clicked.connect(self.cancel_selected);l.addWidget(b)
        self.tabs.addTab(scroll_page(a),"Cuenta MT5")
        a=QWidget();l=QVBoxLayout(a);r=QHBoxLayout();l.addLayout(r)
        b=QPushButton("Consultar Bybit y Fed");b.clicked.connect(self.sources);r.addWidget(b)
        self.live=QCheckBox("Liquidaciones Bybit BTCUSDT en directo");self.live.toggled.connect(lambda v:self.liquidations.start() if v else self.liquidations.stop());r.addWidget(self.live)
        l.addWidget(QLabel("Profundidad de Bybit: volumen ofrecido a distintos precios. No son órdenes de Exness ni predicciones."));self.depth=Depth();l.addWidget(self.depth)
        self.heat=Heat();l.addWidget(QLabel("Mapa histórico de ejecuciones de liquidación observadas • Bybit BTCUSDT"));l.addWidget(self.heat)
        self.feed=QPlainTextEdit();self.feed.setReadOnly(True);l.addWidget(self.feed);self.liq=QPlainTextEdit();self.liq.setReadOnly(True);l.addWidget(self.liq);self.tabs.addTab(scroll_page(a),"Fuentes y liquidez")
        a=QWidget();outer=QVBoxLayout(a);l=section(outer,"01 · Fuentes y actualidad","Datos separados para Bitcoin y oro. Una fuente antigua o sin credenciales no se trata como evidencia vigente.")
        self.research_symbol=QComboBox();self.research_symbol.addItems(SYMBOLS);self.research_symbol.currentTextChanged.connect(self.render_research);l.addWidget(self.research_symbol)
        b=QPushButton("Actualizar fuentes");b.clicked.connect(lambda:self.research.tick(force=True));l.addWidget(b)
        self.source_table=QTableWidget(0,4);self.source_table.setHorizontalHeaderLabels(["Fuente","Estado","Antigüedad","Consulta"]);self.source_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers);self.source_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch);self.source_table.setMinimumHeight(190);l.addWidget(self.source_table)
        l=section(outer,"02 · Noticias, calendario y datos","Titulares, enlaces, fechas y observaciones de las fuentes; no certeza sobre la dirección del mercado.")
        self.research_text=QPlainTextEdit();self.research_text.setReadOnly(True);self.research_text.setMinimumHeight(250);l.addWidget(self.research_text)
        self.model_heat=Heat();l.addWidget(QLabel("CoinGlass: intensidad MODELADA de liquidaciones BTCUSDT Binance; no importes ni datos de oro"));l.addWidget(self.model_heat);self.tabs.addTab(scroll_page(a),"Investigación")
        a=QWidget();root_chat=QHBoxLayout(a);root_chat.setContentsMargins(3,3,3,3)
        left,library=card("Conversaciones");left.setMaximumWidth(325);root_chat.addWidget(left,1)
        b=QPushButton("＋ Nuevo chat");b.clicked.connect(self.new_chat);library.addWidget(b)
        self.chat_library=QComboBox();library.addWidget(self.chat_library)
        for name,fn in (("Abrir conversación",self.open_saved_chat),("Mover a papelera",self.trash_chat),("Restaurar",self.restore_chat),("Vaciar papelera",self.purge_chats)):
            b=QPushButton(name);b.clicked.connect(fn);library.addWidget(b)
        self.refresh_chat_library();library.addWidget(QLabel("Memoria local · preferencias y contexto"))
        self.memory_edit=QPlainTextEdit();self.memory_edit.setPlainText(self.conversations.memory);self.memory_edit.setMaximumHeight(120);library.addWidget(self.memory_edit)
        b=QPushButton("Guardar memoria");b.clicked.connect(lambda:self.conversations.set_memory(self.memory_edit.toPlainText()));library.addWidget(b)
        self.recall_switch=QCheckBox("Recuperar chats relevantes");self.recall_switch.setChecked(self.options.get("recall",False));library.addWidget(self.recall_switch)
        self.personality=QComboBox();self.personality.addItems(["PROFESIONAL","AMIGABLE","CONCISO","HUMOR"]);self.personality.setCurrentText(self.options.get("personality","PROFESIONAL"));library.addWidget(QLabel("Personalidad"));library.addWidget(self.personality);library.addStretch()
        right,l=card("Chat con AKIRA");root_chat.addWidget(right,4)
        self.chat_status=QLabel("Preparando AKIRA. Puedes escribir mientras carga.");self.chat_status.setWordWrap(True);l.addWidget(self.chat_status)
        self.pending_chat=None;self.call_context={};self.call_internet=True;self.call_context_time=0
        self.internet_assistant=QCheckBox("Consultar fuentes actuales de Internet");self.internet_assistant.setChecked(self.options.get("assistant_internet",True));self.internet_assistant.setToolTip("Consulta temas públicos de BTC, oro y macroeconomía. No envía tus datos de cuenta.");l.addWidget(self.internet_assistant)
        self.chat=ChatView();self.chat.setMinimumHeight(260);l.addWidget(self.chat,1)
        for role,txt in self.history:self.chat.appendPlainText(("Tú: " if role=="user" else "AKIRA: ")+txt)
        self.attachment_label=QLabel("Sin adjunto");attachment_row=QHBoxLayout();l.addLayout(attachment_row);attachment_row.addWidget(self.attachment_label,1)
        self.attachment_remove=chat_action(self,"Quitar adjunto",self.clear_attachment,"Cerrar");self.attachment_remove.hide();attachment_row.addWidget(self.attachment_remove)
        r=QHBoxLayout();l.addLayout(r)
        for name,fn in (("Adjuntar documento",self.attach_document),("Adjuntar imagen / video",self.attach_media)):
            r.addWidget(chat_action(self,name,fn,"Adjuntar"))
        r.addStretch()
        self.prompt=QLineEdit();self.prompt.setPlaceholderText("Escribe un mensaje para AKIRA…");self.prompt.returnPressed.connect(self.ask);l.addWidget(self.prompt)
        r=QHBoxLayout();l.addLayout(r)
        for name,fn,key in (("Enviar",self.ask,"Enviar"),("Llamar",lambda:self.navigate("IA y voz"),"Llamar"),("Dictar",self.listen,"IA y voz"),("Escuchar respuesta",self.speak,"Reproducir"),("Detener voz",self.stop_voice,"Detener")):
            r.addWidget(chat_action(self,name,fn,key))
        r.addStretch()
        self.tabs.addTab(a,"Chat")
        a=QWidget();voice_root=QVBoxLayout(a);voice_tabs=QTabWidget();voice_root.addWidget(voice_tabs)
        model_page=QWidget();l=QVBoxLayout(model_page);l=section(l,"Motor neuronal","Gemma y Qwen están incluidos en el instalador. AUTO elige según la memoria disponible.")
        self.model=QLineEdit(self.options.get("model",""));self.model.setReadOnly(True);self.model.setPlaceholderText("Identificador del modelo local");l.addWidget(QLabel("Modelo activo"));l.addWidget(self.model)
        b=QPushButton("Iniciar modelo visual GGUF + proyector");b.clicked.connect(self.launch_vision);l.addWidget(b)
        b=QPushButton("Iniciar servidor local propio (GGUF)");b.clicked.connect(self.launch_model);l.addWidget(b)
        b=QPushButton("Detener servidor propio");b.clicked.connect(lambda:self.submit("runtime-stop",self.runtime.stop,lambda _:self.status.setText("Servidor detenido")));l.addWidget(b)
        self.runtime_status=QLabel("Servidor no gestionado");l.addWidget(self.runtime_status)
        self.preload=QCheckBox("Precargar IA local incluida al iniciar");self.preload.setChecked(True);self.preload.setEnabled(False);self.preload.setText("IA incluida: inicio automático");l.addWidget(self.preload);self.preload.toggled.connect(lambda _:self.save())
        self.model_preference=QComboBox();self.model_preference.addItems(["AUTO","GEMMA","QWEN"]);self.model_preference.setCurrentText(self.options.get("model_preference","AUTO"));l.addWidget(QLabel("Modelo de inicio: AUTO / GEMMA / QWEN"));l.addWidget(self.model_preference)
        b=QPushButton("Iniciar modelo preferido");b.clicked.connect(self.start_preferred);l.addWidget(b)
        self.gpu_layers=QDoubleSpinBox();self.gpu_layers.setDecimals(0);self.gpu_layers.setRange(0,100);self.gpu_layers.setValue(int(self.options.get("gpu_layers",0)));l.addWidget(QLabel("Capas GPU (0 CPU; parcial con Vulkan)"));l.addWidget(self.gpu_layers)
        self.parallel_slots=QComboBox();self.parallel_slots.addItems(["1","2"]);self.parallel_slots.setCurrentText(str(self.options.get("parallel_slots",1)));l.addWidget(QLabel("Solicitudes simultáneas (2 requiere más RAM/VRAM)"));l.addWidget(self.parallel_slots)
        b=QPushButton("Comparar Gemma y Qwen (benchmark)");b.clicked.connect(self.benchmark_models);l.addWidget(b)
        self.context_size=QComboBox();self.context_size.addItems(["1024","2048","3072","4096","8192"]);self.context_size.setCurrentText(str(self.options.get("context_size",2048)));l.addWidget(QLabel("Contexto del modelo (tokens)"));l.addWidget(self.context_size)
        self.cpu_threads=QDoubleSpinBox();self.cpu_threads.setDecimals(0);self.cpu_threads.setRange(1,32);self.cpu_threads.setValue(int(self.options.get("cpu_threads",min(4,os.cpu_count() or 2))));l.addWidget(QLabel("Hilos CPU"));l.addWidget(self.cpu_threads)
        self.hardware_text=QPlainTextEdit();self.hardware_text.setReadOnly(True);self.hardware_text.setMaximumHeight(160);l.addWidget(self.hardware_text)
        for name,fn in (("Detectar hardware y ajustar",self.detect_hardware),("Iniciar IA incluida",self.start_preferred),("Reparar cerebro IA",self.repair_runtime),("Comprobar respuesta del modelo",self.probe_model),("Reparar archivo Gemma incluido",self.fetch_gemma),("Iniciar Gemma incluido",self.start_gemma),("Motivo y registro del modelo",self.model_log)):
            b=QPushButton(name);b.clicked.connect(fn);l.addWidget(b)
        compact_fields(l);compact_actions(l,3);l.addStretch();voice_tabs.addTab(scroll_page(model_page),"Motor neuronal")
        audio_page=QWidget();audio_outer=QHBoxLayout(audio_page);l=section(audio_outer,"01 · Voz y dispositivos","Windows funciona sin servicios externos; Azure necesita credenciales. Comprueba el idioma y prueba el micrófono.")
        self.lang=QComboBox();self.lang.addItems(["es-ES","en-US","zh-CN","AUTO"]);self.lang.setCurrentText(self.options.get("voice_language","es-ES"));l.addWidget(QLabel("Idioma de reconocimiento"));l.addWidget(self.lang)
        self.neural_switch=QCheckBox("Voz neuronal Azure opcional (envía audio y texto al servicio, requiere clave y puede tener coste)");l.addWidget(self.neural_switch)
        self.duplex_switch=QCheckBox("Llamada simultánea Azure con auriculares (experimental, sin cancelación de eco)");l.addWidget(self.duplex_switch)
        self.mic_id=DevicePicker("input",self.options.get("mic_id",""));self.mic_id.setPlaceholderText("Dispositivo de entrada detectado");l.addWidget(QLabel("Micrófono"));l.addWidget(self.mic_id)
        self.speaker_id=DevicePicker("output",self.options.get("speaker_id",""));self.speaker_id.setPlaceholderText("Dispositivo de salida detectado");l.addWidget(QLabel("Altavoz"));l.addWidget(self.speaker_id)
        b=QPushButton("Listar dispositivos y probar micrófono");b.clicked.connect(self.audio_test);l.addWidget(b)
        self.native_voices=[];self.speech_voice=QComboBox();l.addWidget(QLabel("Voz local / Azure"));l.addWidget(self.speech_voice)
        b=QPushButton("Comprobar voces y reconocimiento de Windows");b.clicked.connect(self.check_native_audio);l.addWidget(b)
        b=QPushButton("Probar voz");b.clicked.connect(self.test_voice);l.addWidget(b)
        self.speech_rate=QDoubleSpinBox();self.speech_rate.setRange(-20,20);self.speech_rate.setDecimals(0);self.speech_rate.setSuffix("%");l.addWidget(QLabel("Velocidad de voz"));l.addWidget(self.speech_rate)
        self.lang.currentTextChanged.connect(self.refresh_voices);self.neural_switch.toggled.connect(self.refresh_voices);self.refresh_voices()
        self.speech_voice.activated.connect(lambda *_:self.save())
        self.partial_label=QLabel("");self.partial_label.setWordWrap(True);l.addWidget(self.partial_label);self.speech_partial.connect(self.partial_label.setText)
        b=QPushButton("Interrumpir audio");b.clicked.connect(self.interrupt_audio);l.addWidget(b)
        compact_fields(l);compact_actions(l,2);l.addStretch()
        l=section(audio_outer,"02 · Conversación por voz","AKIRA escucha y responde con el micrófono autorizado. La llamada simultánea con Azure necesita auriculares.")
        self.call_label=QLabel("En espera");l.addWidget(self.call_label);self.brain=Brain(self.gestures);self.brain.setMinimumHeight(320);l.addWidget(self.brain,1);self.call_state.connect(self.call_label.setText);self.call_state.connect(self.brain.set_state);self.call_state.connect(self.home_brain.set_state);self.audio_level.connect(self.brain.set_level);self.audio_level.connect(self.home_brain.set_level);self.call_turn.connect(self.on_call_turn)
        b=QPushButton("Iniciar llamada por turnos");b.clicked.connect(self.start_call);l.addWidget(b)
        b=QPushButton("Terminar llamada");b.clicked.connect(self.end_call);l.addWidget(b)
        b=QPushButton("Color del cerebro en estado actual");b.clicked.connect(self.brain_color);l.addWidget(b)
        for k,v in self.options.get("brain_colors",{}).items():
            if k in self.brain.colors and QColor(v).isValid():self.brain.colors[k]=v;self.home_brain.colors[k]=v
        compact_actions(l,2);voice_tabs.insertTab(0,scroll_page(audio_page),"Llamada y voz");voice_tabs.setCurrentIndex(0);self.tabs.addTab(a,"IA y voz")
        a=QWidget();settings_root=QVBoxLayout(a);settings_tabs=QTabWidget();settings_root.addWidget(settings_tabs)
        self.profile_switches={}
        for s in SYMBOLS:
            page=QWidget();page_layout=QVBoxLayout(page);l=section(page_layout,s+" · Estrategia, capital y protección","Riesgo: pérdida estimada máxima autorizada. R: unidad de riesgo original. ATR: volatilidad. Los límites no garantizan el precio de ejecución.")
            p,_=self.core.profile(s);forms={}
            for group,desc in (("Estrategia y marcos","Elige cómo busca entradas y qué velas utiliza."),("Capital y riesgo","Establece los límites de pérdidas y tamaño de operación."),("Protección y runners","Define cuándo proteger, reducir o prolongar una operación."),("Costes y pausas","Reserva financiación y establece pausas tras pérdidas.")):
                box=section(l,group,desc);f=QFormLayout();f.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow);box.addLayout(f);forms[group]=f
            form=forms["Estrategia y marcos"]
            def form_for(key):
                if key in ("breakeven_r","trail_r","trail_atr","offset_usd","partial_pct","partial_at_r","extend_atr","min_net_goal","lock_profit_r","min_hold_bars"):return forms["Protección y runners"]
                if key in ("carry_usd_per_lot_day","carry_budget_days","streak_pause_hours","streak_limit"):return forms["Costes y pausas"]
                return forms["Capital y riesgo"]
            settings_tabs.addTab(scroll_page(page),"Bitcoin" if s=="BTCUSDm" else "Oro")
            enabled=QCheckBox(s);enabled.setChecked(p.enabled);self.profile_switches[s]=enabled;form.addRow(enabled)
            fields={}
            for key,caption,lo,hi in (("risk_usd","Pérdida estimada máxima (USD)",.01,1e6),("min_rr","Beneficio mínimo por unidad de riesgo (R:R)",1,10),("breakeven_r","Mover stop hacia equilibrio tras ganar (R)",.1,10),("trail_r","Iniciar seguimiento tras ganar (R)",.1,15),("trail_atr","Distancia del stop de seguimiento (ATR)",.1,10),("offset_usd","Ganancia protegida USD",0,1e6),("partial_pct","Cierre parcial % (0 desactiva)",0,75),("partial_at_r","Activación parcial R",1,10),("extend_atr","Extensión única TP ATR (0 desactiva)",0,1.5),("carry_usd_per_lot_day","Financiación estimada USD/lote/día",0,100000),("carry_budget_days","Días de financiación presupuestados",0,30),("symbol_daily_loss","Límite diario USD por símbolo (0 hereda global)",0,1e6),("symbol_exposure_cap","Exposición USD por símbolo (0 hereda global)",0,1e6),("runner_budget_pct","Riesgo runner % del límite monetario",1,100),("min_net_goal","Beneficio neto mínimo estimado (0 desactiva)",0,1e6),("capital_pct","Tope % patrimonio por activo",.01,100),("lock_profit_r","Ganancia neta mínima para SL (R)",0,2),("streak_pause_hours","Horas de pausa por racha",1,72)):
                w=QDoubleSpinBox();w.setRange(lo,hi);w.setDecimals(2);w.setValue(getattr(p,key));fields[key]=w;form_for(key).addRow(caption,w)
            strategy=QComboBox()
            for title,key in (("Adaptativa","ADAPTIVE"),("Solo órdenes pendientes","PENDINGS"),("Solo operaciones runner","RUNNER")):strategy.addItem(title,key)
            strategy.setCurrentIndex(max(0,strategy.findData(p.strategy)));form.addRow("Estrategia",strategy)
            lot_mode=QComboBox();lot_mode.addItem("Calculado según riesgo","automatic");lot_mode.addItem("Fijo","fixed");lot_mode.setCurrentIndex(max(0,lot_mode.findData(p.lot_mode)));forms["Capital y riesgo"].addRow("Modo de lotaje",lot_mode)
            for key,caption,lo,hi in (("fixed_lot","Lote fijo",.001,100),("lot_cap","Tope lote (0 = sin tope)",0,100),("risk_pct","Tope % patrimonio (0 = dinero)",0,100)):
                w=QDoubleSpinBox();w.setRange(lo,hi);w.setDecimals(3);w.setValue(getattr(p,key));fields[key]=w;form_for(key).addRow(caption,w)
            tf=QComboBox();tf.addItems(list(FRAMES));tf.setCurrentText(p.frame);form.addRow("Temporalidad principal (duración de vela)",tf)
            pending=QCheckBox("Solo pendientes");pending.setChecked(p.pending_only);form.addRow(pending)
            button=QPushButton("Guardar todos los ajustes de "+s);l.addWidget(button)
            vg=QCheckBox("Reducir riesgo con volatilidad alta");vg.setChecked(p.volatility_guard);form.addRow(vg)
            ar=QCheckBox("Priorizar por modelo estadístico validado");ar.setChecked(p.adaptive_rank);form.addRow(ar)
            integer_fields={}
            for key,caption,lo,hi in (("max_positions","Máximo posiciones potenciales (incluye pendientes)",1,4),("max_pending","Máximo pendientes",0,4),("streak_limit","Pérdidas consecutivas para pausa (0 desactiva)",0,20),("min_hold_bars","Velas completas antes de proteger",1,8)):
                w=QDoubleSpinBox();w.setDecimals(0);w.setRange(lo,hi);w.setValue(getattr(p,key));integer_fields[key]=w;form_for(key).addRow(caption,w)
            structural=QCheckBox("Ajustar SL a pivotes confirmados, nunca ampliar");structural.setChecked(p.structural_trail);forms["Protección y runners"].addRow(structural)
            pending_runner=QCheckBox("Gestionar pendientes ejecutadas como runners");pending_runner.setChecked(p.pending_runner);forms["Protección y runners"].addRow(pending_runner)
            swap=QCheckBox("Presupuestar swap del contrato (modos admitidos)");swap.setChecked(p.broker_swap);forms["Costes y pausas"].addRow(swap)
            more={}
            for frame in FRAMES:
                box=QCheckBox("Evaluar además "+frame);box.setChecked(frame in p.extra_frames);more[frame]=box;form.addRow(box)
            def apply(checked=False,symbol=s,e=enabled,f=fields,t=tf,q=pending,st=strategy,lm=lot_mode,v=vg,a=ar,m=more,ints=integer_fields,struct=structural,pr=pending_runner,sw=swap):
                try:
                    old,rev=self.core.profile(symbol); values={k:w.value() for k,w in f.items()}
                    self.core.apply(symbol,replace(old,enabled=e.isChecked(),frame=t.currentText(),pending_only=q.isChecked(),strategy=st.currentData(),lot_mode=lm.currentData(),volatility_guard=v.isChecked(),adaptive_rank=a.isChecked(),extra_frames=tuple(k for k,b in m.items() if b.isChecked()),structural_trail=struct.isChecked(),pending_runner=pr.isChecked(),broker_swap=sw.isChecked(),**{k:int(w.value()) for k,w in ints.items()},**values),rev)
                    self.save();self.snapshot={};self.demo_proposals=[];self.demo_choice.clear();self.render();self.status.setText("Ajustes aplicados; actualizar mercado.")
                except Exception as exc:self.status.setText(str(exc))
            button.clicked.connect(apply)
        global_page=QWidget();global_outer=QVBoxLayout(global_page);l=section(global_outer,"Límites compartidos y emergencia","La exposición de Bitcoin y oro comparte el límite global. Pausar no elimina las pendientes.")
        settings_tabs.addTab(scroll_page(global_page),"Capital y seguridad")
        self.global_limit=QDoubleSpinBox();self.global_limit.setRange(.01,1000000);self.global_limit.setValue(self.core.snapshot()["global_limit"]);self.global_limit.setSuffix(" USD");l.addWidget(QLabel("Riesgo máximo conjunto de BTC y oro"));l.addWidget(self.global_limit);b=QPushButton("Aplicar límite global");b.clicked.connect(self.apply_global);l.addWidget(b)
        self.daily_limit=QDoubleSpinBox();self.daily_limit.setRange(.01,1000000);self.daily_limit.setValue(self.core.snapshot()["daily_limit"]);self.daily_limit.setSuffix(" USD");l.addWidget(QLabel("Límite diario UTC de pérdidas realizadas + exposición estimada"));l.addWidget(self.daily_limit);b=QPushButton("Aplicar límite diario");b.clicked.connect(self.apply_daily);l.addWidget(b)
        self.pause=QCheckBox("Pausar propuestas");self.pause.toggled.connect(lambda v:self.core.pause(v));l.addWidget(self.pause)
        emergency=QPushButton("EMERGENCIA · bloquear nuevas entradas");emergency.clicked.connect(self.emergency_pause);l.addWidget(emergency)
        emergency_cancel=QPushButton("EMERGENCIA · retirar pendientes propias");emergency_cancel.clicked.connect(self.emergency_cancel);l.addWidget(emergency_cancel)
        self.background=QCheckBox("Ocultar al cerrar, continuar en bandeja");self.background.setChecked(self.options.get("background",False));self.background.toggled.connect(lambda _:self.save());l.addWidget(self.background)
        self.tabs.addTab(a,"Ajustes")
        a=QWidget();outer=QVBoxLayout(a);l=section(outer,"01 · Informes exportables","Exporta historial y diagnósticos. Los resultados financieros se consultan en Rendimiento.");b=QPushButton("Exportar diagnóstico XLSX");b.clicked.connect(self.export_xlsx);l.addWidget(b)
        b=QPushButton("Exportar diagnóstico PDF");b.clicked.connect(self.export_pdf);l.addWidget(b)
        l=section(outer,"02 · Actualizaciones verificadas","Solo paquetes compatibles, verificados y autorizados.")
        l.addWidget(QLabel("Canal estable: manifiesto, SHA256 y Authenticode. Instalación con confirmación y respaldo local."));b=QPushButton("Buscar actualizaciones firmadas");b.clicked.connect(self.check_updates);l.addWidget(b);b=QPushButton("Descargar actualización verificada (sin ejecutar)");b.clicked.connect(self.download_update);l.addWidget(b);b=QPushButton("Preparar actualización Cleanroom firmada");b.clicked.connect(self.stage_update);l.addWidget(b);b=QPushButton("Instalar actualización preparada");b.clicked.connect(self.install_update);l.addWidget(b);self.update_result=QPlainTextEdit();self.update_result.setReadOnly(True);l.addWidget(self.update_result);l.addStretch();self.tabs.addTab(scroll_page(a),"Informes")
        a=QWidget();outer=QVBoxLayout(a);l=section(outer,"01 · Historial financiero","Datos confirmados por MT5. Resultado neto: ganancias menos costes; no predice resultados futuros.")
        metrics_row=QHBoxLayout();l.addLayout(metrics_row);self.fin_metrics={}
        for key,label in (("net","Resultado neto"),("deals","Ejecuciones"),("commission","Comisiones"),("realized_flow_drawdown","Descenso realizado")):
            w,v=metric(label);metrics_row.addWidget(w);self.fin_metrics[key]=v
        self.fin_period=QComboBox();self.fin_period.addItems(["1","7","30","90"]);self.fin_period.setCurrentText("7");l.addWidget(QLabel("Periodo móvil (días UTC)"));l.addWidget(self.fin_period)
        self.fin_symbol=QComboBox();self.fin_symbol.addItems(["Todos",*SYMBOLS]);l.addWidget(QLabel("Filtrar instrumento"));l.addWidget(self.fin_symbol)
        for name,fn in (("Consultar historial real MT5",self.fetch_financial),("Exportar Excel financiero",self.financial_xlsx),("Exportar PDF financiero",self.financial_pdf)):
            b=QPushButton(name);b.clicked.connect(fn);l.addWidget(b)
        l=section(outer,"02 · Resultados y aprendizaje","Comparaciones de periodos equivalentes; el aprendizaje necesita muestra suficiente.")
        self.fin_text=QPlainTextEdit();self.fin_text.setReadOnly(True);self.fin_text.setMinimumHeight(260);l.addWidget(self.fin_text);b=QPushButton("Guardar referencia y comparar periodos equivalentes");b.clicked.connect(self.compare_financial);l.addWidget(b);
        b=QPushButton("Evaluar experiencia de AKIRA (90 días)");b.clicked.connect(self.learn_trades);l.addWidget(b);
        self.experience_filter=QCheckBox("Omitir hipótesis con historial consistentemente negativo (muestra suficiente)");self.experience_filter.setChecked(self.options.get("experience_filter",False));self.experience_filter.toggled.connect(lambda _:self.save());l.addWidget(self.experience_filter);self.tabs.addTab(scroll_page(a),"Rendimiento")
        a=QWidget();outer=QVBoxLayout(a);l=section(outer,"Auditoría y motivos","Selecciona una fila para ver la explicación. Los errores antiguos no indican necesariamente un fallo actual.");r=QHBoxLayout();l.addLayout(r);self.log_filter=QComboBox();self.log_filter.addItems(["Todos","Errores","Trading","IA","Fuentes","Otros"]);r.addWidget(self.log_filter);b=QPushButton("Actualizar registros");b.clicked.connect(self.render_logs);r.addWidget(b);self.log_table=studio_table(["Fecha y hora","Área","Evento","Resumen"]);self.log_table.setMinimumHeight(260);l.addWidget(self.log_table,2);self.log_text=QPlainTextEdit();self.log_text.setReadOnly(True);self.log_text.setMinimumHeight(140);l.addWidget(self.log_text,1);self.visible_logs=[];self.log_table.currentCellChanged.connect(self.show_log_detail);self.log_filter.currentTextChanged.connect(self.render_logs);self.tabs.addTab(a,"Registros")
        a=QWidget();system_root=QVBoxLayout(a);l=section(system_root,"01 · Privacidad y configuración","Las credenciales se cifran localmente. Personaliza la interfaz en Apariencia.")
        self.fps=QComboBox();self.fps.addItems(["5","10","15","20","30","60"]);self.fps.setCurrentText(str(self.options.get("fps",30)));l.addWidget(QLabel("FPS de los nodos"));l.addWidget(self.fps)
        self.theme_choice=QComboBox();self.theme_choice.addItems(list(PRESETS));self.theme_choice.setCurrentText(normalize(self.options.get("studio",{"theme":self.options.get("theme","AKIRA Original")}))["theme"]);l.addWidget(QLabel("Tema"));l.addWidget(self.theme_choice)
        self.fps.currentTextChanged.connect(self.apply_appearance);self.theme_choice.currentTextChanged.connect(self.apply_appearance)
        self.privacy=QCheckBox("Ocultar identificadores en nuevo contexto IA y vista de registros");self.privacy.setChecked(self.options.get("privacy",False));l.addWidget(self.privacy);self.privacy.toggled.connect(lambda _:self.save());self.privacy.toggled.connect(lambda _:self.render_account())
        b=QPushButton("Configurar PIN de apertura");b.clicked.connect(self.configure_pin);l.addWidget(b)
        b=QPushButton("Quitar PIN de apertura");b.clicked.connect(self.remove_pin);l.addWidget(b)
        b=QPushButton("Activar inicio con Windows");b.clicked.connect(lambda:self.set_startup(True));l.addWidget(b)
        b=QPushButton("Desactivar inicio con Windows");b.clicked.connect(lambda:self.set_startup(False));l.addWidget(b)
        l=section(system_root,"02 · Windows y región","Herramientas de escritorio, región, hora e instalación.")
        self.desktop_app=QComboBox();self.desktop_app.addItems(list(APP_NAMES));l.addWidget(self.desktop_app)
        b=QPushButton("Abrir aplicación seleccionada");b.clicked.connect(self.open_desktop_app);l.addWidget(b)
        self.region=QLineEdit(self.options.get("region","Guatemala"));l.addWidget(QLabel("País / región (preferencia local)"));l.addWidget(self.region)
        self.time_zone=QComboBox();self.time_zone.addItems(["UTC","America/Guatemala","America/New_York","Europe/London","Asia/Tokyo"]);self.time_zone.setCurrentText(self.options.get("timezone","UTC"));l.addWidget(QLabel("Zona horaria de pantalla"));l.addWidget(self.time_zone)
        b=QPushButton("Guardar preferencias regionales");b.clicked.connect(self.save);l.addWidget(b)
        b=QPushButton("Importar perfiles Cleanroom compatibles");b.clicked.connect(self.import_profiles);l.addWidget(b)
        b=QPushButton("Crear respaldo local de configuración e historial");b.clicked.connect(lambda:self.submit("local-backup",lambda:str(local_backup(self.store)),self.status.setText));l.addWidget(b)
        b=QPushButton("Instalar wheel en entorno Python separado");b.clicked.connect(self.install_local_wheel);l.addWidget(b)
        b=QPushButton("Desinstalar AKIRA…");b.setProperty("emergency",True);b.clicked.connect(self.uninstall);l.addWidget(b)
        l.addStretch();system_scroll=QScrollArea();system_scroll.setWidgetResizable(True);system_scroll.setWidget(a);self.tabs.addTab(system_scroll,"Sistema y privacidad")
        self.provider_key=QComboBox();self.provider_key.addItems(list(KEYS));l.insertWidget(0,self.provider_key)
        b=QPushButton("Guardar o retirar credencial (DPAPI)");b.clicked.connect(self.configure_provider);l.insertWidget(1,b)
        b=QPushButton("Medir recursos NVIDIA y RAM");b.clicked.connect(lambda:self.submit("telemetry",telemetry,lambda v:self.hardware_text.setPlainText(dump(v))));l.insertWidget(0,b)
        self.appearance=Appearance(self);self.tabs.addTab(scroll_page(self.appearance),"Apariencia")
        self.build_personal_page()
        install_shell(self,base,layout,self.brand_title)
        self.tray=QSystemTrayIcon(QApplication.instance().windowIcon(),self)
        menu=QMenu();menu.addAction("Abrir",self.show);menu.addAction("Pausar",lambda:self.pause.setChecked(True));menu.addAction("Salir",self.exit_all);self.tray.setContextMenu(menu);self.tray.activated.connect(lambda reason:self.show() if reason==QSystemTrayIcon.ActivationReason.DoubleClick else None)
        self.exiting=False;self.timer=QTimer(self);self.timer.setInterval(250);self.timer.timeout.connect(self.poll);self.timer.start()
        self.cycle=QTimer(self);self.cycle.setInterval(5000);self.cycle.timeout.connect(self.refresh);self.cycle.start()
        self.protect_timer=QTimer(self);self.protect_timer.setInterval(5000);self.protect_timer.timeout.connect(self.protection_cycle);self.protect_timer.start()
        self.health_timer=QTimer(self);self.health_timer.setInterval(3000);self.health_timer.timeout.connect(lambda:self.submit("health",self.runtime.watchdog,self.model_health));self.health_timer.start()
        self.research_timer=QTimer(self);self.research_timer.setInterval(3000);self.research_timer.timeout.connect(self.refresh_research);self.research_timer.start()
        self.apply_appearance(save=False)
        self.internet_assistant.toggled.connect(lambda _:self.save())
        self.internet_timer=QTimer(self);self.internet_timer.setInterval(30000);self.internet_timer.timeout.connect(self.check_internet);self.internet_timer.start()
    def detach_market(self):
        if self.detached_window is None:
            w=QWidget(self,Qt.WindowType.Window);w.setWindowTitle("AKIRA · Mercado");layout=QVBoxLayout(w);self.detached_chart=Chart();layout.addWidget(self.detached_chart);w.resize(850,480);self.detached_window=w
        screens=QApplication.screens()
        if len(screens)>1:
            choices=[str(i+1)+" · "+s.name() for i,s in enumerate(screens)]
            name,ok=QInputDialog.getItem(self,"Monitor","Selecciona pantalla",choices,0,False)
            if not ok:return
            g=screens[choices.index(name)].availableGeometry();self.detached_window.resize(min(850,g.width()),min(480,g.height()));self.detached_window.move(g.topLeft())
        self.detached_window.show();self.render()
    def import_profiles(self):
        if self.demo.armed or self.demo.uncertain or any(k.startswith("auto-") or k in ("demo-order","demo-arm","protection") for k in self.jobs):self.status.setText("Desautoriza MT5 antes de importar");return
        path,_=QFileDialog.getOpenFileName(self,"Configuración Cleanroom compatible","","JSON (*.json)")
        if not path:return
        try:values=read_profiles(path)
        except Exception as exc:self.status.setText(str(exc));return
        if QMessageBox.question(self,"Importar perfiles","¿Importar los perfiles y límites validados? Se respalda el estado anterior. Reinicia AKIRA para recargar controles; no se importa autorización.")!=QMessageBox.StandardButton.Yes:return
        try:
            local_backup(self.store)
            imported=Core({s:__import__("akira.core",fromlist=["Profile"]).Profile(**values["profiles"][s]) for s in SYMBOLS},values["global_limit"],values["daily_limit"])
            self.core.pause(True);self.auto.stop();self.store.save(imported,self.options)
            self.core=imported;self.core.pause(True);self.demo.core=imported;self.auto.core=imported
            self.exiting=True;self.close();QApplication.quit()
        except Exception as exc:self.status.setText(str(exc))
    def install_local_wheel(self):
        py,_=QFileDialog.getOpenFileName(self,"Seleccionar Python instalado de confianza","","Python (python.exe python3.exe)")
        if not py:return
        wheel,_=QFileDialog.getOpenFileName(self,"Seleccionar wheel local de confianza","","Wheel (*.whl)")
        if not wheel:return
        if QMessageBox.question(self,"Instalar biblioteca","¿Instalar "+Path(wheel).name+" en entorno separado de AKIRA? Solo usa un archivo de origen confiable; el paquete puede contener código.")!=QMessageBox.StandardButton.Yes:return
        self.submit("user-wheel",lambda:install_wheel(self.store.root,py,wheel),self.status.setText)
    def compare_financial(self):
        if not self.financial:return
        account=tuple(self.snapshot.get("account_id",[]))
        if len(account)!=3:return
        current=report_snapshot(self.financial,account,VERSION)
        previous=self.store.events_of(("report_baseline",))
        matched=[r["payload"] for r in previous if r["payload"].get("scope")==current["scope"]]
        comparable=[compare_reports(r,current) for r in reversed(matched)]
        result=next((x for x in comparable if x["status"]=="DESCRIPTIVE_ONLY"),{"status":"NO_COMPARABLE_BASELINE","note":"Guarda periodos separados de igual duración y misma moneda/filtro."})
        self.store.event("report_baseline",current);self.fin_text.appendPlainText(dump(result))
    def launch_vision(self):
        if not self.model_change_allowed():return
        exe,_=QFileDialog.getOpenFileName(self,"Servidor llama.cpp de confianza","","Ejecutable (*.exe)")
        if not exe:return
        model,_=QFileDialog.getOpenFileName(self,"Modelo multimodal compatible","","GGUF (*.gguf)")
        if not model:return
        projector,_=QFileDialog.getOpenFileName(self,"Proyector visual correspondiente al modelo","","GGUF (*.gguf)")
        if not projector:return
        self.model.setText(Path(model).name);self.save()
        threads=int(self.cpu_threads.value());layers=int(self.gpu_layers.value())
        self.submit("runtime-start",lambda:self.runtime.launch(exe,model,threads=threads,context=4096,layers=layers,slots=1,projector=projector),lambda _:self.runtime_status.setText("Modelo visual iniciado; verifica compatibilidad"))
    def attach_media(self):
        if not self.runtime.vision:self.status.setText("Inicia primero un modelo visual GGUF compatible con su proyector.");return
        path,_=QFileDialog.getOpenFileName(self,"Medio local","","Imágenes y videos (*.png *.jpg *.jpeg *.webp *.bmp *.mp4 *.mov *.mkv *.webm *.avi)")
        if not path:return
        session=self.conversations.id
        ext=Path(path).suffix.lower()
        ffmpeg=None
        if ext in (".mp4",".mov",".mkv",".webm",".avi"):
            ffmpeg,_=QFileDialog.getOpenFileName(self,"FFmpeg de confianza (muestras del primer minuto, sin audio)","","FFmpeg (ffmpeg.exe)")
            if not ffmpeg:return
        def run():
            frames=video_samples(path,ffmpeg) if ffmpeg else [(0,image_data(path))]
            return {"name":Path(path).name,"images":[x[1] for x in frames],"times":[x[0] for x in frames],"note":"Muestras visuales sin audio" if ffmpeg else "Imagen local"}
        def done(data):
            if session==self.conversations.id:self.attachment=data;self.attachment_label.setText(data["name"]+" · "+data["note"])
        self.submit("attachment",run,done)
    def check_internet(self):
        def done(r):
            self.internet_badge.setText(r["message"]);self.internet_badge.setToolTip("Prueba independiente; no demuestra conexión al bróker.")
        self.submit("internet-check",network_probe,done)
    def choose_terminal(self):
        if self.demo.armed or any(k.startswith("auto-") or k in ("MT5","demo-order","demo-arm","demo-disarm","protection") for k in self.jobs):self.status.setText("Desautoriza MT5 y espera a que finalice la consulta antes de cambiar terminal.");return
        path,_=QFileDialog.getOpenFileName(self,"Selecciona terminal64.exe de MetaTrader 5","","MetaTrader 5 (terminal64.exe terminal.exe)")
        if not path:return
        try:configure_terminal(path);self.options["mt5_terminal"]=path;self.save();self.snapshot={};self.render_account();self.refresh()
        except ValueError as e:self.status.setText(str(e))
    def reset_terminal(self):
        if self.demo.armed or any(k.startswith("auto-") or k in ("MT5","demo-order","demo-arm","demo-disarm","protection") for k in self.jobs):self.status.setText("Desautoriza MT5 y espera a que finalice la consulta.");return
        configure_terminal("");self.options.pop("mt5_terminal",None);self.save();self.snapshot={};self.refresh()
    def open_terminal(self):
        path=self.options.get("mt5_terminal","")
        if not path:self.choose_terminal();return
        try:
            import subprocess
            if not Path(path).is_file():raise OSError("Terminal no encontrado")
            subprocess.Popen([path],shell=False);self.status.setText("MetaTrader 5 abierto. Inicia sesión si es necesario.");QTimer.singleShot(2500,self.refresh)
        except OSError:self.status.setText("No se pudo abrir el terminal. Selecciona su ejecutable nuevamente.")
    def uninstall(self):
        if not getattr(sys,"frozen",False):self.status.setText("Desinstalación disponible en la aplicación instalada.");return
        if self.demo.armed or self.demo.uncertain or any(k.startswith("auto-") or k in ("protection","demo-order","demo-arm","demo-disarm","cancel-owned","position-close") for k in self.jobs):self.status.setText("Desautoriza MT5 y resuelve las solicitudes en curso antes de desinstalar.");return
        root=Path(sys.executable).resolve().parent;candidates=sorted(root.glob("unins*.exe"))
        if len(candidates)!=1:self.status.setText("Abre Aplicaciones instaladas de Windows y selecciona AKIRA.");return
        if QMessageBox.question(self,"Desinstalar AKIRA","¿Cerrar AKIRA y abrir su desinstalador? Las operaciones del bróker no se cierran. El desinstalador preguntará si deseas borrar chats, ajustes y modelos descargados.")!=QMessageBox.StandardButton.Yes:return
        import subprocess
        self.exiting=True
        try:subprocess.Popen([str(candidates[0])],shell=False,cwd=str(root));self.close();QApplication.quit()
        except OSError:self.exiting=False;self.status.setText("No se pudo abrir el desinstalador.")
    def check_native_audio(self):
        def done(r):
            from akira.whisper_local import available
            self.native_voices=r.get("voices",[]);self.refresh_voices()
            r={**r,"local_recognizer_included":available()};self.hardware_text.setPlainText(dump(r));self.partial_label.setText(("Reconocimiento local incluido. " if r["local_recognizer_included"] else "Reconocimiento Windows: "+str(len(r.get("recognizers",[])))+". ")+str(len(r.get("voices",[])))+" voces Windows instaladas. Detalles en Motor neuronal.")
        self.submit("audio-check",self.voice.devices,done)
    def test_voice(self):
        if "voice" in self.jobs or "call" in self.jobs:return
        if not self.configure_audio(inputs=False):return
        language=self.lang.currentText();voice=self.speech_voice.currentText();rate=self.speech_rate.value()
        if self.neural_switch.isChecked():
            if QMessageBox.question(self,"Prueba de voz","¿Enviar este texto de prueba a Azure Speech?")==QMessageBox.StandardButton.Yes:self.submit("voice",lambda:self.speech.speak("Hola, soy AKIRA.",language,voice,rate),lambda _:self.partial_label.setText("Prueba de voz terminada"))
        else:
            selected=self.speech_voice.currentData() or ""
            self.queue_native_voice("speak",{"text":"Hola, soy AKIRA.","language":language,"voice":selected,"rate":int(rate/2)},lambda _:self.partial_label.setText("Prueba de voz terminada"))
    def build_personal_page(self):
        a=QWidget();outer=QVBoxLayout(a);r=QHBoxLayout();outer.addLayout(r,1)
        agenda,box=card("Agenda y recordatorios locales");r.addWidget(agenda,1)
        note=QLabel("Los recordatorios aparecen mientras AKIRA está abierta o en bandeja. No se envían mensajes externos.");note.setWordWrap(True);box.addWidget(note)
        self.agenda_text=QLineEdit();self.agenda_text.setPlaceholderText("¿Qué quieres recordar?");box.addWidget(self.agenda_text)
        from PySide6.QtWidgets import QDateTimeEdit
        from PySide6.QtCore import QDateTime
        self.agenda_date=QDateTimeEdit(QDateTime.currentDateTime().addSecs(3600));self.agenda_date.setCalendarPopup(True);self.agenda_date.setDisplayFormat("dd/MM/yyyy HH:mm");box.addWidget(self.agenda_date)
        b=QPushButton("Guardar recordatorio");b.clicked.connect(self.add_agenda);box.addWidget(b)
        self.agenda_table=studio_table(["Fecha local","Recordatorio","Estado"]);box.addWidget(self.agenda_table,1)
        b=QPushButton("Marcar como completado");b.clicked.connect(lambda:self.change_agenda(False));box.addWidget(b);b=QPushButton("Eliminar seleccionado");b.clicked.connect(lambda:self.change_agenda(True));box.addWidget(b)
        devices,d=card("Dispositivos y aplicaciones");r.addWidget(devices,1)
        note=QLabel("Vincula tu propio Home Assistant compatible. AKIRA usa solo las entidades que seleccionas y confirma cada acción; no accede a tu red por iniciativa del modelo.");note.setWordWrap(True);d.addWidget(note)
        form=QFormLayout();d.addLayout(form);self.home_url=QLineEdit(self.options.get("home_url",""));self.home_url.setPlaceholderText("https://tu-servidor");form.addRow("Servidor HTTPS",self.home_url);self.home_light=QLineEdit(self.options.get("home_light",""));self.home_light.setPlaceholderText("light.escritorio");form.addRow("Luz",self.home_light);self.home_media=QLineEdit(self.options.get("home_media",""));self.home_media.setPlaceholderText("media_player.altavoz");form.addRow("Reproductor",self.home_media)
        b=QPushButton("Configurar token cifrado");b.clicked.connect(self.home_token);d.addWidget(b)
        b=QPushButton("Guardar y comprobar dispositivos");b.clicked.connect(self.check_home);d.addWidget(b)
        for name,q in (("Encender luces","enciende las luces"),("Apagar luces","apaga las luces"),("Luces azules","pon las luces azules"),("Pausar música","pausa la música"),("Reanudar música","reanuda la música"),("Siguiente canción","siguiente canción"),("Abrir calculadora","abre calculadora"),("Abrir explorador","abre explorador")):
            b=QPushButton(name);b.clicked.connect(lambda checked=False,q=q:self.personal_command(q));d.addWidget(b)
        compact_actions(d,2);self.personal_result=QLabel("Sin vincular");self.personal_result.setWordWrap(True);d.addWidget(self.personal_result);d.addStretch()
        self.tabs.addTab(scroll_page(a),"Asistente personal");self.refresh_agenda()
    def refresh_agenda(self):
        self.agenda_visible=sorted(self.agenda.rows,key=lambda x:(x["done"],x["at"]))
        from datetime import datetime
        fill_table(self.agenda_table,[(datetime.fromtimestamp(x["at"]).strftime("%d/%m/%Y %H:%M"),x["text"],"Completado" if x["done"] else "Pendiente") for x in self.agenda_visible])
        if self.agenda.error:self.status.setText(self.agenda.error)
    def add_agenda(self):
        try:self.agenda.add(self.agenda_text.text(),self.agenda_date.dateTime().toSecsSinceEpoch());self.agenda_text.clear();self.refresh_agenda()
        except (ValueError,OSError) as e:self.status.setText(str(e))
    def change_agenda(self,delete):
        i=self.agenda_table.currentRow()
        if not 0<=i<len(self.agenda_visible):return
        ident=self.agenda_visible[i]["id"]
        if delete and QMessageBox.question(self,"Agenda","¿Eliminar este recordatorio?")!=QMessageBox.StandardButton.Yes:return
        try:(self.agenda.delete if delete else self.agenda.dismiss)(ident);self.refresh_agenda()
        except (ValueError,OSError) as e:self.status.setText(str(e))
    def home_token(self):
        token,ok=QInputDialog.getText(self,"Home Assistant","Token de acceso de tu instalación:",QLineEdit.EchoMode.Password)
        if ok:
            try:save_credential("AKIRA_HOME_TOKEN",token);self.personal_result.setText("Token cifrado guardado.")
            except Exception:self.personal_result.setText("No se pudo guardar el token.")
    def home_config(self):
        return Home(self.options.get("home_url",""),self.options.get("home_light",""),self.options.get("home_media",""))
    def check_home(self):
        try:
            url=home_endpoint(self.home_url.text());light=self.home_light.text().strip();media=self.home_media.text().strip()
            if light:home_entity(light,"light")
            if media:home_entity(media,"media_player")
            home=Home(url,light,media);self.options.update({"home_url":url,"home_light":light,"home_media":media});self.save()
            self.submit("home-check",home.status,lambda result:self.personal_result.setText(dump(result)))
        except ValueError as e:self.personal_result.setText(str(e))
    def personal_command(self,q):
        command=personal_intent(q)
        if not command:return False
        action,params=command;session=self.conversations.id
        def done(answer):
            self.personal_result.setText(answer)
            if self.conversations.append(session,q,answer):self.history=list(self.conversations.turns);self.chat.appendPlainText("AKIRA: "+answer)
        if action=="agenda":
            pending=[x for x in self.agenda.rows if not x["done"]]
            from datetime import datetime
            done("\n".join(datetime.fromtimestamp(x["at"]).strftime("%d/%m %H:%M")+" · "+x["text"] for x in sorted(pending,key=lambda x:x["at"])) or "No tienes recordatorios pendientes.");return True
        if "personal-action" in self.jobs:done("Hay una acción en curso.");return True
        if QMessageBox.question(self,"Acción autorizada","¿Ejecutar esta solicitud?\n"+q)!=QMessageBox.StandardButton.Yes:return True
        try:
            if action=="app":fn=lambda:open_application(params["name"])
            else:
                home=self.home_config();fn=lambda:home.execute(action,params)
            self.submit("personal-action",fn,done)
        except ValueError as e:done(str(e))
        return True
    def refresh_activity_view(self):
        selected=self.activity_filter.currentText();rows=[x for x in self.activity_rows if selected=="Todo" or x[1]==selected]
        fill_table(self.home_activity,list(reversed(rows[-100:])))
    def notice(self,message):
        if self.notice_rows and self.notice_rows[-1]==message:return
        self.notice_rows.append(message);self.home_alerts.setText("\n".join(list(self.notice_rows)[-3:]))
        if hasattr(self,"header_alerts"):self.header_alerts.setText(str(len(self.notice_rows)))
    def show_log_detail(self,row,*args):
        if 0<=row<len(self.visible_logs):self.log_text.setPlainText(dump(self.visible_logs[row]))
        else:self.log_text.clear()
    def update_daily(self,expected):
        if len(expected)!=3:return
        zone=self.time_zone.currentText()
        def done(data):
            if tuple(self.snapshot.get("account_id",[]))!=expected or self.time_zone.currentText()!=zone:return
            net=data["summary"]["net"]
            self.day_net_text=f"{net:+,.2f} {data['currency']}"
            self.day_zone=zone;self.day_scope=expected
            self.home_metrics["day_net"].setText("••••" if self.hide_amounts.isChecked() else self.day_net_text)
            self.home_metrics["day_net"].setToolTip("Día "+data["local_date"]+" · "+zone+" · desde "+data["from_utc"])
        self.submit("daily-summary",lambda:daily_report(expected,zone),done)
    def navigate(self,name):
        for i in range(self.tabs.count()):
            if self.tabs.tabText(i)==name:self.tabs.setCurrentIndex(i);return
    def show_activity(self,row):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        stamp=datetime.fromtimestamp(row.get("time",time.time()),ZoneInfo(self.time_zone.currentText())).strftime("%H:%M:%S")
        message=format_event(row);line=stamp+" · "+message;self.activity_text.appendPlainText(line);self.activity_rows.append((stamp,event_category(row),message.replace("\n"," | ")));self.refresh_activity_view()
        self.terminal_pending.append((row.get("time",time.time()),"terminal",{"area":event_category(row),"stage":row.get("stage"),"message":message}))
        if row.get("stage")=="GATEWAY_RESULT":
            reaction="Confirmado" if row.get("code")=="BROKER_ACCEPTED" else "Descartado"
            self.home_brain.react(reaction);self.brain.react(reaction)
    def request_market_review(self):
        self.review_requested=True
        self.refresh()

    def preview_markets(self):
        if "market-preview" in self.jobs:return
        snap=self.snapshot;profiles={s:self.core.profile(s) for s in SYMBOLS}
        self.activity_text.appendPlainText("Vista previa de ambos activos: solo lectura, no se envían órdenes.")
        def done(rows):
            self.demo_text.setPlainText(dump(rows))
            for row in rows:
                self.show_activity({"stage":"REVIEW","symbol":row.get("symbol",""),"message":display_value(row.get("code","")),"count":len(row.get("candidates",[]))})
        self.submit("market-preview",lambda:market_preview(snap,profiles),done)
    def refresh_research(self):
        self.research.tick()
        for source,row in self.research.snapshot().items():
            marker=(row.get("status"),row.get("fetching"),row.get("fetched"))
            if marker!=self.activity_sources.get(source):
                self.activity_sources[source]=marker;self.show_activity({"stage":"SOURCE","source":source,"status":marker[0],"fetching":marker[1]})
        if self.tabs.tabText(self.tabs.currentIndex())=="Investigación":self.render_research()
    def render_research(self):
        s=self.research_symbol.currentText();rows=self.research.snapshot(s)
        compact={k:{**v,"data":{a:b for a,b in v["data"].items() if a!="grid"} if isinstance(v.get("data"),dict) else v.get("data")} for k,v in rows.items()}
        self.source_table.setRowCount(len(rows))
        for i,(name,row) in enumerate(rows.items()):
            for j,v in enumerate((name,display_value(row.get("status")),str(row.get("age_seconds"))+" s" if row.get("age_seconds") is not None else "—","En curso" if row.get("fetching") else "—")):self.source_table.setItem(i,j,QTableWidgetItem(v))
        self.research_text.setPlainText(dump(compact))
        cg=rows.get("CoinGlass modeled",{});self.model_heat.data=cg.get("data",{}) if cg.get("status")=="OK" else {};self.model_heat.update()
    def apply_appearance(self,*args,save=True):
        raw=self.options.get("studio",{"theme":self.theme_choice.currentText()});pref=normalize(raw)
        if self.sender() is self.theme_choice and pref["theme"]!=self.theme_choice.currentText():
            pref=normalize({**pref,"theme":self.theme_choice.currentText(),"colors":{}})
            if hasattr(self,"appearance"):self.appearance.value=pref;self.appearance.load_controls()
        self.options["studio"]=pref
        if self.theme_choice.currentText()!=pref["theme"]:
            self.theme_choice.blockSignals(True);self.theme_choice.setCurrentText(pref["theme"]);self.theme_choice.blockSignals(False)
        c=palette(pref);fps=int(self.fps.currentText())
        for b in (self.brain,self.home_brain,self.appearance.preview):
            b.set_shape(pref["avatar_shape"]);b.set_fps(fps);b.configure(pref["autonomous"],pref["learn"],pref["motion"]/100,pref["speed"]/100,pref["glow"]/100,c["accent"],c["secondary"])
        self.studio_surface.apply(pref);self.setStyleSheet(studio_style(pref))
        for i,button in enumerate(self.nav_buttons):button.setIcon(navigation_icon(self.tabs.tabText(i),c["accent"]))
        self.header_alerts.setIcon(navigation_icon("Notificaciones",c["accent"]))
        for label in self.findChildren(QLabel):
            if label.property("studioIcon"):label.setPixmap(navigation_icon(label.property("studioIcon"),c["accent"]).pixmap(28,28))
        for chart in [self.chart,*self.home_charts.values(),self.detached_chart]:
            if chart is not None:chart.set_palette(c)
        if hasattr(self,'reference_controller'):
            for plot in self.reference_controller.plots:plot.set_palette(c)
        if save:self.save()

    def configure_provider(self):
        key=self.provider_key.currentText();value,ok=QInputDialog.getText(self,"Credencial local",key+" (vacío elimina del vault; una variable de entorno externa puede seguir activa):",QLineEdit.EchoMode.Password)
        if not ok:return
        try:save_credential(key,value);self.status.setText("Configuración del proveedor guardada en DPAPI.")
        except Exception:self.status.setText("No se pudo modificar el vault; archivo anterior preservado.")
    def configure_pin(self):
        if self.options.get("pin"):
            current,ok=QInputDialog.getText(self,"PIN actual","PIN:",QLineEdit.EchoMode.Password)
            if not ok or not verify_pin(current,self.options["pin"]):return
        new,ok=QInputDialog.getText(self,"PIN local","Nuevo PIN (6 a 12 dígitos):",QLineEdit.EchoMode.Password)
        if not ok:return
        again,ok=QInputDialog.getText(self,"PIN local","Repetir PIN:",QLineEdit.EchoMode.Password)
        if not ok or new!=again:return
        try:self.options["pin"]=pin_hash(new);self.hide_amounts.setChecked(True);self.save();self.status.setText("PIN de apertura y revelado de importes configurado; no cifra archivos.")
        except ValueError as e:self.status.setText(str(e))
    def remove_pin(self):
        if not self.options.get("pin"):return
        current,ok=QInputDialog.getText(self,"PIN local","PIN actual:",QLineEdit.EchoMode.Password)
        if ok and verify_pin(current,self.options["pin"]):self.options.pop("pin",None);self.save()
    def set_startup(self,enabled):
        if QMessageBox.question(self,"Inicio Windows","¿Cambiar el inicio automático de AKIRA? No autoriza trading.")!=QMessageBox.StandardButton.Yes:return
        self.submit("startup",lambda:startup(enabled),lambda r:self.status.setText("Inicio automático: "+str(r)))
    def open_desktop_app(self):
        name=self.desktop_app.currentText()
        if QMessageBox.question(self,"Abrir aplicación","¿Abrir "+name+"?")!=QMessageBox.StandardButton.Yes:return
        self.submit("desktop-open",lambda:open_application(name),self.status.setText)
    def brain_color(self):
        state=self.brain.state
        color=QColorDialog.getColor(QColor(self.brain.colors.get(state,"#7892a5")),self,"Color de "+state)
        if color.isValid():self.brain.colors[state]=color.name();self.home_brain.colors[state]=color.name();self.appearance.preview.colors[state]=color.name();self.brain.update();self.home_brain.update();self.save()
    def emergency_cancel(self):
        self.emergency_pause()
        expected=tuple(self.snapshot.get("account_id",[]))
        if not self.demo.armed or self.demo.uncertain:self.status.setText("No se puede retirar automáticamente: autoriza y concilia la cuenta.");return
        if QMessageBox.question(self,"Emergencia","¿Retirar todas las pendientes de AKIRA verificadas en esta cuenta? No cierra posiciones ni retira órdenes ajenas.")!=QMessageBox.StandardButton.Yes:return
        self.submit("cancel-owned",lambda:cancel_all_owned(self.demo,expected),self.auto_result)
    def emergency_pause(self):
        self.core.pause(True);self.pause.setChecked(True);self.auto_switch.setChecked(False);self.demo_proposals=[];self.demo_choice.clear()
        self.store.event("emergency_pause",{"note":"No cierra posiciones ni elimina pendientes; se conserva protección y el usuario puede cancelar pendientes propias."})
        self.status.setText("ENTRADAS BLOQUEADAS · las pendientes existentes pueden ejecutarse; revisa Cuenta MT5 para retirarlas.")
    def apply_costs(self):
        self.pause.setChecked(True);self.auto_switch.setChecked(False)
        for s in SYMBOLS:
            profile,rev=self.core.profile(s);self.core.apply(s,profile,rev)
        self.demo_proposals=[];self.demo_choice.clear();self.save();self.status.setText("Costes guardados, revisiones anteriores invalidadas.")
    def apply_daily(self):
        self.core.set_daily(self.daily_limit.value());self.save();self.demo_proposals=[];self.demo_choice.clear()
        self.status.setText("Límite diario UTC actualizado; se invalidaron propuestas anteriores.")
    def apply_global(self):
        self.core.set_global(self.global_limit.value());self.save();self.demo_proposals=[];self.demo_choice.clear()
        self.status.setText("Límite global aplicado; revisar exposición existente.")
    def save(self):
        self.options['assistant_internet']=self.internet_assistant.isChecked()
        if not self.neural_switch.isChecked():self.options['native_voice']=self.speech_voice.currentData() or ''
        self.options={**self.options,"hide_amounts":self.hide_amounts.isChecked(),"voice_language":self.lang.currentText(),"mic_id":self.mic_id.text(),"speaker_id":self.speaker_id.text(),"fps":int(self.fps.currentText()),"theme":self.theme_choice.currentText(),"privacy":self.privacy.isChecked(),"recall":self.recall_switch.isChecked(),"region":self.region.text()[:80],"timezone":self.time_zone.currentText(),"model":self.model.text(),"commission":self.demo_commission.value(),"slip":self.demo_slip.value(),"background":self.background.isChecked(),"brain_colors":dict(self.brain.colors),"personality":self.personality.currentText(),"experience_filter":self.experience_filter.isChecked(),"preload":self.preload.isChecked(),"model_preference":self.model_preference.currentText(),"gpu_layers":int(self.gpu_layers.value()),"parallel_slots":int(self.parallel_slots.currentText()),"context_size":int(self.context_size.currentText()),"cpu_threads":int(self.cpu_threads.value())};self.store.save(self.core,self.options)
    def submit(self,key,fn,done):
        if key not in self.jobs:
            pool=self.protect_pool if key=="protection" else self.trade_pool if key in ("MT5","demo-arm","demo-disarm","cancel-owned","position-close","financial") else self.auto_pool if key.startswith("auto-") else self.ai_pool if key in ("demo-order","chat","call","idea-review") else self.pool
            self.jobs[key]=(pool.submit(fn),done)
    def poll(self):
        if self.pending_chat:
            if not self.pending_chat.valid(self.prompt.text().strip(),self.conversations.id,self.attachment):self.pending_chat=None
            elif self.model_ready and 'chat' not in self.jobs:self.pending_chat=None;self.ask()
        if 'call' in self.jobs and time.monotonic()-self.call_context_time>1:
            self.call_context=self.assistant_context();self.call_internet=self.internet_assistant.isChecked();self.call_context_time=time.monotonic()
        self.attachment_remove.setVisible(self.attachment is not None)
        for key,(f,done) in list(self.jobs.items()):
            if f.done():
                del self.jobs[key]
                try:done(f.result())
                except Exception as e:
                    message=friendly_error(key,e);self.status.setText(message);self.store.event("error",{"task":key,"detail":str(e)[:300],"error_type":type(e).__name__,"error_code":getattr(e,"code","")})
                    self.notice(message)
                    if key in ("personal-action","home-check"):self.personal_result.setText("No se pudo confirmar la solicitud. "+str(e)[:180])
                    if key=="MT5":
                        self.mt5_connected=False;self.connection_badge.setText("MT5 desconectado · reintentando");self.snapshot={};self.render_account();self.render()
                    if key=="financial":self.financial=None;self.fin_text.setPlainText("MT5 no devolvió el historial. "+str(e)[:180])
                    if key in ("call","voice","audio-check"):self.partial_label.setText(message);self.call_label.setText("Error · "+message);self.call_state.emit("Error")
                    if key=="chat":
                        self.model_ready=bool(self.runtime.ready and self.runtime.proc is not None and self.runtime.proc.poll() is None)
                        if getattr(self,'chat_session',self.conversations.id)!=self.conversations.id:continue
                        self.chat.appendPlainText("AKIRA: "+message);self.chat_status.setText(message)
                        # Preserve the failed input for a deliberate retry, without re-running an operation.
                        if getattr(self,"last_chat_input","") and not self.prompt.text():self.prompt.setText(self.last_chat_input)
                    if key in ("runtime-start","runtime-repair","model-selection"):self.runtime_status.setText(message)
                    if key=="upgrade-install":self.updating=False;self.cycle.start();self.update_result.setPlainText(str(e))
        if "call" not in self.jobs:
            if "chat" in self.jobs:state="Pensando"
            elif "voice" in self.jobs:state="Hablando"
            elif any(k.startswith("auto-") or k in ("MT5","market-preview","idea-review","demo-order") for k in self.jobs):state="Analizando"
            else:state="En espera"
            self.brain.set_state(state);self.home_brain.set_state(state)
        for item in self.agenda.due():
            if item["id"] not in self.agenda_notified:
                self.agenda_notified.add(item["id"]);self.notice("Recordatorio: "+item["text"]);self.tray.showMessage("AKIRA · Recordatorio",item["text"])
        self.home_metrics["cycle"].setText("Analizando" if any(k.startswith("auto-") or k=="MT5" for k in self.jobs) else f"{max(0,self.cycle.remainingTime()//1000):02d} s" if self.mt5_connected else "Sin MT5")
        if self.live.isChecked():
            status,rows=self.liquidations.snapshot();self.heat.data=realized_grid(rows,time.time());self.heat.update();self.liq.setPlainText(status+" | "+str(len(rows))+" eventos desde conexión\n"+dump(rows[-12:]))
    def protection_cycle(self):
        if self.updating or not self.demo.armed or "protection" in self.jobs:return
        snapshot=self.snapshot;commission=self.demo_commission.value()
        def work():
            rows=[]
            for fn in (lambda:manage(self.demo,snapshot,commission),lambda:maintain(self.demo)):
                try:rows.extend(fn())
                except Exception as exc:rows.append({"code":"PROTECTION_WORKER_ERROR","detail":str(exc)[:180]})
            return rows
        self.submit("protection",work,self.auto_result)
    def refresh(self):
        if self.updating:return
        frames={s:(self.core.profile(s)[0].frame,*self.core.profile(s)[0].extra_frames) for s in SYMBOLS}
        rev=self.core.snapshot()["revisions"]
        def done(value):
            if self.core.snapshot()["revisions"]!=rev:return
            if self.snapshot.get("account_id")!=value.get("account_id"):self.demo_proposals=[];self.demo_choice.clear();self.financial=None;self.fin_text.clear();self.experience=None;self.experience_at=0;self.experience_requested=0;self.macro_cache=None;self.macro_at=0;self.macro_requested=0
            self.snapshot=value;self.mt5_connected=True;self.connection_badge.setText("MT5 conectado · "+value.get("account_mode","—"));self.render();self.render_account();
            for instrument,market in value.get("symbols",{}).items():
                bars=market.get("bars",[])
                key=(tuple(value.get("account_id",())),market.get("frame"),bars[-1].opened if bars else None,market.get("error"))
                if not hasattr(self,"terminal_market"):self.terminal_market={}
                if self.terminal_market.get(instrument)!=key:
                    self.terminal_market[instrument]=key
                    message=(f"{len(bars)} velas cerradas. Piloto "+("activo" if self.auto.enabled else "en espera de autorización")
                             if bars else market.get("error","Esperando historial del bróker"))
                    self.show_activity({"stage":"READ","symbol":instrument,"frame":market.get("frame"),"message":message})
            if getattr(self,"review_requested",False):
                self.review_requested=False
                self.preview_markets()
            if self.demo.armed and (tuple(value.get("account_id",[]))!=(*self.demo.armed,self.demo.armed_mode) or value.get("currency")!=self.demo.armed_currency):
                self.demo.invalidate_entries();self.auto_switch.setChecked(False);self.pause.setChecked(True);self.submit("demo-disarm",self.demo.disarm,lambda _:None)
            from datetime import datetime
            from zoneinfo import ZoneInfo
            self.status.setText("MT5 leído · "+datetime.now(ZoneInfo(self.time_zone.currentText())).strftime("%H:%M:%S %Z"))
            if time.time()-self.day_checked>=60 or self.day_scope!=tuple(value.get("account_id",[])) or getattr(self,"day_zone",None)!=self.time_zone.currentText():
                self.day_checked=time.time();self.update_daily(tuple(value.get("account_id",[])))
            commission=self.demo_commission.value();slip=self.demo_slip.value();model=self.model.text()
            if time.time()-self.experience_requested>=1800 and len(value.get("account_id",[]))==3 and value.get("currency")=="USD":
                self.refresh_experience(False)
            if time.time()-self.macro_requested>=3600 and len(value.get("account_id",[]))==3:self.refresh_macro(False)
            if self.auto_switch.isChecked() and "demo-order" not in self.jobs:
                exp=self.current_experience();use_filter=self.experience_filter.isChecked()
                research={s:self.research_evidence(s) for s in SYMBOLS}
                for symbol in SYMBOLS:
                    self.submit("auto-"+symbol,lambda s=symbol:self.auto.step(value,model,commission,slip,research,only_symbol=s,experience=exp,experience_filter=use_filter,trace=self.market_activity.emit),self.auto_result)
        self.submit("MT5",lambda:market_snapshot(frames),done)
    def toggle_amounts(self,*args):
        if not self.hide_amounts.isChecked() and self.options.get("pin"):
            value,accepted=QInputDialog.getText(self,"Mostrar importes","PIN para mostrar los importes de Inicio y Cuenta:",QLineEdit.EchoMode.Password)
            if not accepted or not verify_pin(value,self.options["pin"]):
                self.hide_amounts.blockSignals(True);self.hide_amounts.setChecked(True);self.hide_amounts.blockSignals(False)
                self.status.setText("Importes protegidos; PIN no confirmado.")
        self.render_account();self.save()
    def sync_home_auto(self):
        self.home_auto.blockSignals(True);self.home_auto.setChecked(self.auto_switch.isChecked());self.home_auto.blockSignals(False)
    def show_notifications(self):
        QMessageBox.information(self,"Notificaciones de AKIRA","\n\n".join(list(self.notice_rows)[-20:]) or "No hay notificaciones en esta sesión.")
    def render_account(self):
        v=self.snapshot;mode=v.get("account_mode","DESCONECTADO")
        authorized=bool(self.demo.armed and tuple(v.get("account_id",[]))==(*self.demo.armed,self.demo.armed_mode) and v.get("currency")==self.demo.armed_currency and not self.demo.uncertain)
        hidden=self.hide_amounts.isChecked()
        self.account_label.setText("Cuenta: "+mode);self.account_label.setToolTip(("AUTORIZADA" if authorized else "SIN AUTORIZAR")+" · Patrimonio: "+("••••" if hidden else str(v.get("equity","—"))+" "+str(v.get("currency",""))))
        summary=dump({k:("••••" if hidden and k in ("balance","equity","margin","margin_free","margin_level") else v.get(k)) for k in ("account_mode","balance","equity","margin","margin_free","margin_level","currency","trade_allowed")})
        self.account_summary.setText(summary)
        self.home_markets.setPlainText(dump({s:{k:d.get(k) for k in ("bid","ask","tick_time","frame","error")} for s,d in v.get("symbols",{}).items()}))
        def money(value):return "••••" if hidden else f"{value:,.2f} {v.get('currency','')}" if isinstance(value,(int,float)) else "—"
        for key in ("balance","equity"):self.home_metrics[key].setText(money(v.get(key)))
        if self.day_scope!=tuple(v.get("account_id",[])):self.day_net_text="—"
        self.home_metrics["day_net"].setText("••••" if hidden else self.day_net_text)
        self.home_metrics["floating"].setText(money(v["equity"]-v["balance"]) if isinstance(v.get("equity"),(int,float)) and isinstance(v.get("balance"),(int,float)) else "—")
        c=palette(self.options.get('studio',{}));floating=v.get('equity',0)-v.get('balance',0) if isinstance(v.get('equity'),(int,float)) and isinstance(v.get('balance'),(int,float)) else 0
        self.home_metrics['floating'].setStyleSheet('color:'+c['green' if floating>=0 else 'red']+';');self.home_metrics['day_net'].setStyleSheet('color:'+c['red' if self.day_net_text.startswith('-') else 'green']+';');self.home_metrics['limit'].setStyleSheet('color:'+c['gold']+';')
        limits=self.core.snapshot();self.home_metrics["limit"].setText("••••" if hidden else f"{limits['reserved']:,.2f} / {limits['global_limit']:,.2f} USD")
        for s in SYMBOLS:
            d=v.get("symbols",{}).get(s,{});bid=d.get("bid");fresh=time.time()-10<=d.get("tick_time",0)<=time.time()+2
            self.home_prices[s].setText(f"{bid:,.2f} · BID"+("" if fresh else " · último dato") if isinstance(bid,(int,float)) else "Sin cotización")
            self.home_charts[s].set_data(d.get("bars",[]),d.get("frame","M30"),"Precio")
        for table,rows,keys in ((self.position_table,v.get("positions",[]),("symbol","ticket","volume","open","sl","tp","profit")),(self.pending_table,v.get("orders",[]),("symbol","ticket","volume","entry","sl","tp"))):
            table.setRowCount(len(rows))
            for i,row in enumerate(rows):
                for j,key in enumerate(keys):
                    item=QTableWidgetItem("••••" if (key=="ticket" and self.privacy.isChecked()) or (hidden and key in ("volume","profit")) else str(row.get(key,"—")))
                    if key=="ticket":item.setData(Qt.ItemDataRole.UserRole,row.get(key))
                    table.setItem(i,j,item)
    def render(self):
        s=self.symbol.currentText(); data=self.snapshot.get("symbols",{}).get(s,{})
        if self.view_frame.currentText() in FRAMES:data=data_for(data,self.view_frame.currentText())
        frame=data.get("frame",self.core.profile(s)[0].frame)
        self.chart.empty_reason=(str(data.get("error")) if data.get("error") else
            (f"MT5 aún no ha entregado velas cerradas de {s} en {frame}. Se reintenta en la próxima lectura." if self.mt5_connected else
             "Esperando conexión con MetaTrader 5. Puedes elegir tu terminal en Cuenta MT5."))
        if self.detached_chart is not None:self.detached_chart.empty_reason=self.chart.empty_reason
        self.chart.digits=data.get("digits",2)
        self.chart.display_zone=self.time_zone.currentText();self.chart.set_quote(data.get('bid'),data.get('tick_time',0))
        if self.detached_chart is not None:self.detached_chart.digits=self.chart.digits
        if self.detached_chart is not None:self.detached_chart.display_zone=self.time_zone.currentText();self.detached_chart.set_quote(data.get('bid'),data.get('tick_time',0))
        bars=data.get("bars",[]);self.chart.set_data(bars,data.get("frame","M30"),self.chart_mode.currentText())
        levels=[]
        for r in self.snapshot.get("positions",[])+self.snapshot.get("orders",[]):
            if r["symbol"]!=s:continue
            for k,color in (("open","#60a5fa"),("entry","#60a5fa"),("sl","#ef6880"),("tp","#30d1a0")):
                if isinstance(r.get(k),(int,float)) and r[k]>0:levels.append((k.upper(),r[k],color))
        self.chart.set_levels(levels)
        if self.detached_chart is not None:self.detached_chart.set_data(bars,data.get("frame","M30"),self.chart_mode.currentText());self.detached_chart.set_levels(levels)
        if not bars:
            self.analysis.setPlainText(data.get("error","Sin datos"))
            if hasattr(self,'reference_controller'):self.reference_controller.market_clear(self.chart.empty_reason)
            return
        p,rev=self.core.profile(s);now=time.time()
        try:
            ind=extra(bars,data.get("frame",p.frame),now)
            choices,diagnostic=([],{"code":"PAUSED"}) if self.core.snapshot()["paused"] else multi_ranked(s,p,rev,self.snapshot.get("symbols",{}).get(s,{}),now)
            prop=choices[0].proposal if choices else None
            if hasattr(self,'reference_controller'):self.reference_controller.market(data,ind,diagnostic)
            self.analysis.setPlainText(dump({"instrumento":s,"fuente":"MT5","bid":data["bid"],"ask":data["ask"],"indicadores":ind,"hipotesis":vars(prop) if prop else None,"calidad_heuristica":[{"propuesta":vars(x.proposal),"puntuacion":x.score,"evidencia":x.evidence} for x in choices],"diagnostico":diagnostic,"estado":"Puntuación heurística, no probabilidad; sin aprobación ni envío"}))
        except Exception as e:
            self.analysis.setPlainText(str(e))
            if hasattr(self,'reference_controller'):self.reference_controller.market_clear(str(e))
    def close_positions(self,all_owned):
        from akira.manual_close import close_confirmed
        from akira.demo import MAGIC
        if "position-close" in self.jobs:return
        if not self.demo.armed or self.demo.uncertain:
            self.status.setText("Autoriza la cuenta detectada en Motor y ejecución antes de cerrar posiciones.")
            return
        selected={self.position_table.item(index.row(),1).data(Qt.ItemDataRole.UserRole)
                  for index in self.position_table.selectionModel().selectedRows()
                  if self.position_table.item(index.row(),1) is not None}
        rows={row["ticket"]:dict(row) for row in self.snapshot.get("positions",[])
              if row.get("magic")==MAGIC and row["symbol"] in SYMBOLS and (all_owned or row["ticket"] in selected)}
        if not rows:
            self.status.setText("No hay posiciones de AKIRA en la selección.")
            return
        identity=tuple(self.snapshot.get("account_id",()))
        if identity!=(*self.demo.armed,self.demo.armed_mode):return
        permit=self.demo.authorization
        details="\n".join(f"{v['symbol']} · {v['volume']} lotes" for v in rows.values())
        if QMessageBox.question(self,"Cerrar posiciones · "+self.demo.armed_mode,
                f"¿Enviar al bróker el cierre de {len(rows)} posiciones en la cuenta {self.demo.armed_mode}?\n"+details,
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        def done(messages):
            self.refresh()
            QMessageBox.information(self,"Resultado de los cierres","\n".join(messages) or "Solicitud cancelada.")
        self.submit("position-close",lambda:close_confirmed(self.demo,identity,rows,permit),done)

    def toggle_auto(self,enabled):
        if not enabled:self.auto.stop();return
        if not self.demo.armed:
            self.auto_switch.setChecked(False);self.status.setText("Autoriza primero la cuenta en Operaciones para activar el piloto.");self.navigate("Operaciones");return
        kind=self.demo.armed_mode
        if QMessageBox.question(self,"Piloto "+kind,"¿Autorizar nuevas órdenes automáticas en "+kind+" hasta desactivarlo? "+("RIESGO DE PÉRDIDA DE DINERO REAL." if kind=="REAL" else "Fondos virtuales."))!=QMessageBox.StandardButton.Yes:
            self.auto_switch.setChecked(False);return
        try:self.auto.enable();self.refresh()
        except Exception as e:self.auto_switch.setChecked(False);self.demo_text.appendPlainText(str(e))
    def auto_result(self,rows):
        for row in rows:
            self.demo_text.appendPlainText(explain(row)+"\n"+dump(redact(row) if self.privacy.isChecked() else row))
            if row.get("code") not in ("BROKER_ACCEPTED","PROTECTION_ACCEPTED"):self.store.event("candidate_diagnostic",row)
        if self.demo.uncertain or not self.demo.armed or any(r.get("code")=="BROKER_RECONCILED_REAUTHORIZE" for r in rows):self.auto_switch.setChecked(False)
        self.render_account()
    def prepare_demo(self):
        s=self.symbol.currentText();data=self.snapshot.get("symbols",{}).get(s,{})
        p,rev=self.core.profile(s)
        try:
            choices,diagnostic=multi_ranked(s,p,rev,data,time.time());self.demo_proposals=[x.proposal for x in choices];self.idea_details={x.proposal.id:{"proposal":vars(x.proposal),"score":x.score,"evidence":x.evidence} for x in choices}
            for idea in self.idea_details.values():self.store.event("idea",idea)
            self.demo_choice.clear()
            for x in self.demo_proposals:self.demo_choice.addItem(f"{x.symbol} {'BUY' if x.side==1 else 'SELL'} {x.kind} {x.frame} {x.entry:.2f}")
            self.demo_text.setPlainText(dump({"diagnostico":diagnostic,"candidatos":[{"propuesta":vars(x.proposal),"score":x.score,"evidencia":x.evidence} for x in choices]}))
        except Exception as e:self.demo_proposals=[];self.demo_choice.clear();self.demo_text.setPlainText(str(e))
    def show_idea(self,index):
        if 0<=index<len(self.demo_proposals):
            self.idea_detail.setPlainText(dump(self.idea_details.get(self.demo_proposals[index].id,{})))
        else:self.idea_detail.clear()
    def review_selected(self):
        i=self.demo_choice.currentIndex()
        if not 0<=i<len(self.demo_proposals):return
        p=self.demo_proposals[i];idea=self.idea_details.get(p.id,{})
        evidence={"quality":idea.get("evidence",{}),"external_research":self.research_evidence(p.symbol)}
        model=self.model.text()
        def run():
            result=request_review(p,model,evidence)
            return {"proposal_id":p.id,"review":vars(result),"note":"No enviado"}
        def done(r):self.store.event("idea_review",r);self.idea_detail.appendPlainText(dump(r))
        self.submit("idea-review",run,done)
    def cancel_selected(self):
        row=self.pending_table.currentRow()
        item=self.pending_table.item(row,1) if row>=0 else None
        if item is None:return
        ticket=int(item.data(Qt.ItemDataRole.UserRole));expected=tuple(self.snapshot.get("account_id",[]))
        if not self.demo.armed or expected!=(*self.demo.armed,self.demo.armed_mode):self.status.setText("Autoriza primero la cuenta actual.");return
        if QMessageBox.question(self,"Retirar pendiente",f"¿Retirar pendiente propia #{ticket} en {self.demo.armed_mode}? No cierra posiciones.")!=QMessageBox.StandardButton.Yes:return
        self.auto_switch.setChecked(False)
        def done(r):self.status.setText(dump(r));self.refresh()
        self.submit("cancel-owned",lambda:cancel_owned(self.demo,ticket,expected),done)
    def arm_demo(self):
        if self.updating or "model-benchmark" in self.jobs:return
        account=self.snapshot.get("account_id")
        if not account or time.time()-self.snapshot.get("time",0)>30 or account[2] not in ("DEMO","REAL"):
            self.demo_text.appendPlainText("Actualiza MT5; se requiere cuenta demo/real identificada.");self.refresh();return
        kind=account[2]
        currency=self.snapshot.get("currency","")
        msg=f"Cuenta {kind} · {account[0]} · {account[1]} · moneda {currency}. Los límites siguen en USD; si la cuenta usa otra moneda se necesita cotización FX del broker."
        if kind=="REAL":msg+=" DINERO REAL: existe riesgo de pérdida. Se aplican topes adicionales de capital. ¿Autorizar esta cuenta?"
        else:msg+=" ¿Autorizar operaciones con fondos virtuales?"
        if QMessageBox.question(self,"Autorizar "+kind,msg)!=QMessageBox.StandardButton.Yes:return
        self.auto_switch.setChecked(False);self.demo.invalidate_entries()
        def done(r):
            self.demo_text.appendPlainText(dump(r));self.render_account()
        self.submit("demo-arm",lambda:self.demo.arm(tuple(account),real_confirmed=kind=="REAL",expected_currency=currency),done)
    def disarm_demo(self):
        self.demo.invalidate_entries();self.pause.setChecked(True);self.auto_switch.setChecked(False);self.submit("demo-disarm",self.demo.disarm,lambda _:self.demo_text.appendPlainText("Cuenta desautorizada"))
    def send_demo(self):
        i=self.demo_choice.currentIndex()
        if self.auto_switch.isChecked():self.demo_text.appendPlainText("Desactiva el piloto para envío manual.");return
        if i<0 or i>=len(self.demo_proposals):return
        expected=tuple(self.snapshot.get("account_id",[]))
        if not self.demo.armed or expected!=(*self.demo.armed,self.demo.armed_mode):self.demo_text.appendPlainText("Autoriza la cuenta actual antes del envío.");return
        p=self.demo_proposals[i]; data=self.snapshot.get("symbols",{}).get(p.symbol,{})
        data=data_for(data,p.frame or self.core.profile(p.symbol)[0].frame)
        if not data.get("bars"):return
        try:evidence={"mt5_closed_bars":extra(data["bars"],data["frame"],time.time())}
        except Exception as e:self.demo_text.appendPlainText(str(e));return
        external=self.research_evidence(p.symbol);guard=event_guard(p.symbol,external,time.time())
        if guard:self.demo_text.appendPlainText(dump(guard));return
        evidence["external_research"]=external
        evidence["quality"]=self.idea_details.get(p.id,{}).get("evidence",{})
        profile,_=self.core.profile(p.symbol);evidence["calibration"]=context_for(self.current_experience(),p.symbol,p.frame or profile.frame,p,evidence["quality"]);evidence["experience"]=experience_for(self.current_experience(),p.symbol,p.frame or profile.frame,p.kind,profile.strategy)
        model=self.model.text();commission=self.demo_commission.value();slip=self.demo_slip.value()
        if QMessageBox.question(self,"Enviar a "+self.demo.armed_mode,dump(vars(p))+"\\nComisión estimada: "+str(commission)+" USD/lote. ¿Solicitar revisión IA y enviar a la cuenta autorizada si se cumplen controles?")!=QMessageBox.StandardButton.Yes:return
        permit=self.core.entry_token();authorization=self.demo.authorization
        if self.core.paused() or permit.is_set():self.demo_text.appendPlainText("Entradas pausadas; no se solicita revisión.");return
        def run():
            review=request_review(p,model,evidence)
            return self.demo.execute(p,review,evidence,commission,slip,expected=expected,permit=permit,authorization=authorization)
        self.submit("demo-order",run,lambda r:self.auto_result([r]))
    def flush_terminal(self):
        if not self.terminal_pending:
            return
        pending=list(self.terminal_pending)
        self.store.record_batch(pending)
        self.terminal_pending.clear()

    def render_logs(self):
        self.flush_terminal()
        rows=self.store.history(200);rows=redact(rows) if self.privacy.isChecked() else rows;selected=self.log_filter.currentText();shown=[];display=[]
        from datetime import datetime
        from zoneinfo import ZoneInfo
        for row in rows:
            kind=str(row.get("kind",""));p=row.get("payload",{});area="Errores" if kind=="error" else "Trading" if any(x in kind for x in ("candidate","order","protection","demo","trade")) else "IA" if any(x in kind for x in ("model","brain","inference")) else "Otros"
            if kind=="terminal":
                area={"Ejecución":"Trading","Análisis":"Trading","Inteligencia":"IA","Fuentes":"Fuentes","Diagnóstico":"Otros"}.get(p.get("area"),"Otros")
            if selected!="Todos" and selected!=area:continue
            stamp=datetime.fromtimestamp(row.get("time",0),ZoneInfo(self.time_zone.currentText())).strftime("%d/%m %H:%M:%S")
            summary=(p.get("message","") if kind=="terminal" else friendly_error(p.get("task",""),p.get("detail","")) if kind=="error" else display_value(p.get("code",kind)))
            shown.append(row);display.append((stamp,area,kind.replace("_"," ").capitalize(),summary))
        selected_row=self.log_table.currentRow()
        previous=self.visible_logs[selected_row] if 0<=selected_row<len(self.visible_logs) else None
        if shown==self.visible_logs:return
        self.visible_logs=shown;fill_table(self.log_table,display)
        if shown:
            active=shown.index(previous) if previous in shown else 0
            self.log_table.selectRow(active);self.show_log_detail(active)
        else:self.log_text.clear()
    def model_change_allowed(self):
        if self.demo.armed or any(k.startswith("auto-") or k in ("demo-order","call","chat","idea-review","runtime-start","runtime-repair","model-benchmark") for k in self.jobs):
            self.runtime_status.setText("Termina solicitudes y desautoriza cuenta antes de cambiar el cerebro.");return False
        return True
    def benchmark_models(self):
        if not self.model_change_allowed():return
        if self.runtime.proc is not None:self.runtime_status.setText("Detén el servidor principal antes de comparar modelos.");return
        root=(Path(sys.executable).parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parent)/"components"
        models=[root/"qwen2.5-1.5b-instruct-q4_k_m.gguf",root/GEMMA_NAME]
        if not models[1].is_file():models[1]=self.store.root/"models"/GEMMA_NAME
        layers=int(self.gpu_layers.value());exe=next(iter((root/("vulkan" if layers else "cpu")).rglob("llama-server.exe")),None)
        if not exe or not all(p.is_file() for p in models):self.runtime_status.setText("Se requieren ambos modelos y el motor.");return
        if QMessageBox.question(self,"Comparar modelos","Se ejecutarán ambos modelos sucesivamente con preguntas sintéticas, sin cuenta de trading. ¿Iniciar?")!=QMessageBox.StandardButton.Yes:return
        threads=int(self.cpu_threads.value());context=int(self.context_size.currentText());slots=int(self.parallel_slots.currentText())
        def done(r):self.store.event("model_benchmark",r);self.hardware_text.setPlainText(dump(r))
        self.submit("model-benchmark",lambda:compare_models(exe,models,threads,context,layers,slots),done)
    def probe_model(self):
        model=self.model.text()
        def run():
            start=time.monotonic();answer=local_chat("Responde solo AKIRA_OK",{},model)
            return {"response":answer,"seconds":round(time.monotonic()-start,2),"exact_match":answer.strip()=="AKIRA_OK","note":"Prueba de generación, no evaluación de capacidad financiera."}
        self.submit("brain-probe",run,lambda r:self.hardware_text.setPlainText(dump(r)))
    def fetch_gemma(self):
        root=(Path(sys.executable).parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parent)/"components"
        if (root/GEMMA_NAME).is_file():self.runtime_status.setText("Gemma ya está incluido. Pulsa Iniciar Gemma incluido; no necesitas descargarlo.");return
        if QMessageBox.question(self,"Reparar Gemma","Recuperar Gemma 4 E2B (3.1 GB) si falta en la instalación. Se verificará SHA256. ¿Continuar?")!=QMessageBox.StandardButton.Yes:return
        self.submit("gemma-download",lambda:download_gemma(self.store.root),lambda r:self.hardware_text.setPlainText(dump(r)))
    def component_root(self):
        return getattr(self,'validation_component_root',(Path(sys.executable).parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parent)/'components')
    def start_gemma(self):
        if not self.model_change_allowed():return
        root=self.component_root()
        model=root/GEMMA_NAME
        if not model.is_file():model=self.store.root/"models"/GEMMA_NAME
        layers=int(self.gpu_layers.value());mode="vulkan" if layers else "cpu"
        exe=next(iter((root/mode).rglob("llama-server.exe")),None)
        if not exe or not model.is_file():self.runtime_status.setText("Faltan archivos del modelo incluido. Reinstala AKIRA o utiliza Reparar archivo Gemma incluido.");return
        threads=int(self.cpu_threads.value());context=int(self.context_size.currentText());slots=int(self.parallel_slots.currentText())
        self.model_ready=False;self.model.setText(model.name);self.save();self.runtime_status.setText("Cargando Gemma…")
        self.submit("runtime-start",lambda:self.runtime.launch(exe,model,threads=threads,context=context,layers=layers,slots=slots),lambda _:self.model_health("Cargando Gemma…"))
    def start_preferred(self):
        if "runtime-start" in self.jobs or "model-selection" in self.jobs:return
        choice=self.model_preference.currentText();self.save()
        if self.demo.armed or any(k.startswith("auto-") or k in ("demo-order","call","chat") for k in self.jobs):
            self.runtime_status.setText("Desautoriza entradas y termina solicitudes de IA antes de cambiar el modelo.");return
        if choice=="GEMMA":self.start_gemma();return
        if choice=="QWEN":self.bundled_model();return
        root=self.component_root()
        present=(root/GEMMA_NAME).is_file() or (self.store.root/"models"/GEMMA_NAME).is_file()
        def done(hw):
            plan=select_model(hw,present)
            self.hardware_text.setPlainText(dump({"hardware":hw,"plan":plan}))
            self.cpu_threads.setValue(plan["threads"]);self.context_size.setCurrentText(str(plan["context"]));self.gpu_layers.setValue(plan["layers"]);self.parallel_slots.setCurrentText(str(plan["slots"]))
            self.save()
            if self.demo.armed:return
            if plan["model"]=="gemma":self.start_gemma()
            else:self.bundled_model()
        self.submit("model-selection",detect_hardware,done)
    def detect_hardware(self):
        def done(data):
            self.hardware_text.setPlainText(dump(data));self.gpu_layers.setValue(data["suggested_gpu_layers"]);self.cpu_threads.setValue(data["suggested_threads"]);self.context_size.setCurrentText(str(data["suggested_context"]));self.save()
        self.submit("hardware",detect_hardware,done)
    def repair_runtime(self):
        if not self.model_change_allowed():return
        self.submit("runtime-repair",self.runtime.repair,self.runtime_status.setText)
    def model_log(self):
        self.submit("runtime-log",lambda:{**self.runtime.diagnostic(),"inference":inference_diagnostics()},lambda r:self.hardware_text.setPlainText(dump(r)))
    def bundled_model(self):
        if not self.model_change_allowed():return
        root=self.component_root()
        layers=int(self.gpu_layers.value()); mode="vulkan" if layers else "cpu"
        exe=next(iter((root/mode).rglob("llama-server.exe")),None);model=root/"qwen2.5-1.5b-instruct-q4_k_m.gguf"
        if not exe or not model.is_file():self.runtime_status.setText("Componentes no instalados");return
        self.model.setText(model.name)
        threads=int(self.cpu_threads.value());context=int(self.context_size.currentText());slots=int(self.parallel_slots.currentText());self.save()
        self.submit("runtime-start",lambda:self.runtime.launch(exe,model,threads=threads,context=context,layers=layers,slots=slots),lambda _:self.runtime_status.setText("Cargando modelo incluido"))
    def launch_model(self):
        if not self.model_change_allowed():return
        exe,_=QFileDialog.getOpenFileName(self,"Servidor llama.cpp","","Ejecutable (*.exe)")
        if not exe:return
        model,_=QFileDialog.getOpenFileName(self,"Modelo GGUF","","Modelo (*.gguf)")
        if not model:return
        threads=int(self.cpu_threads.value());context=int(self.context_size.currentText());slots=int(self.parallel_slots.currentText());layers=int(self.gpu_layers.value());self.model.setText(Path(model).name);self.save()
        self.submit("runtime-start",lambda:self.runtime.launch(exe,model,threads=threads,context=context,layers=layers,slots=slots),lambda _:self.runtime_status.setText("Servidor iniciado; esperando salud"))
    def do_replay(self):
        s=self.symbol.currentText();data=self.snapshot.get("symbols",{}).get(s,{})
        bars=data.get("bars",[])
        if len(bars)<55:self.status.setText("Historial insuficiente");return
        p,_=self.core.profile(s);cost=max(0,data["ask"]-data["bid"])
        def done(r):self.store.event("replay",r);self.analysis.setPlainText(dump(r))
        self.submit("replay",lambda:replay(s,p,bars,cost),done)
    def stress_study(self):
        s=self.symbol.currentText();d=self.snapshot.get("symbols",{}).get(s,{})
        bars=d.get("bars",[]);p,_=self.core.profile(s)
        spread=max(0,d.get("ask",0)-d.get("bid",0))
        # Cost-price research proxy, not broker account currency.
        slip=spread*.5;commission=0
        def done(row):self.store.event("stress_research",row);self.analysis.setPlainText(dump(row))
        self.submit("stress",lambda:stress(s,p,bars,spread,slip,commission),done)
    def tick_study(self):
        s=self.symbol.currentText();p,rev=self.core.profile(s);expected=tuple(self.snapshot.get("account_id",[]));d=self.snapshot.get("symbols",{}).get(s,{})
        if len(expected)!=3 or d.get("tick_value",0)<=0:self.status.setText("Actualiza MT5 primero");return
        if self.demo.armed:self.status.setText("Desautoriza nuevas entradas antes del estudio intensivo");return
        days,ok=QInputDialog.getItem(self,"Ticks históricos","Días de cotizaciones",["1","3","7"],1,False)
        if not ok:return
        if self.snapshot.get("currency")!="USD":self.status.setText("Replay con costes monetarios todavía requiere cuenta USD");return
        slip=self.demo_slip.value()*d["point"];unit=d["tick_size"]/d["tick_value"];commission=self.demo_commission.value()*unit
        carry,ok=QInputDialog.getDouble(self,"Coste de financiación","Coste estimado USD/lote/día (proxy)",0,0,10000,2)
        if not ok:return
        def run():
            bars,ticks=tick_history(s,p.frame,expected,int(days));return replay_ticks(s,p,bars,ticks,slip,commission,carry*unit)
        def done(row):
            self.store.event("tick_study",row);self.analysis.setPlainText(dump(row))
        self.submit("tick-study",run,done)
    def research_evidence(self,symbol):
        rows=self.research.evidence(symbol)
        if self.macro_cache and time.time()-self.macro_at<7200:
            pairs={}
            for key,value in self.macro_cache["pairs"].items():
                if key.startswith(symbol+" / ") or key.endswith(" / "+symbol):
                    v=value["recent_30"]
                    if v.get("r") is not None:pairs[key]={"r":round(v["r"],3),"n":v["n"],"to":v["to"]}
            if pairs:rows["Macro correlations"]={"data":pairs,"age_seconds":round(time.time()-self.macro_at)}
        return rows
    def correlations(self):
        self.refresh_macro(True)
    def refresh_macro(self,manual):
        expected=tuple(self.snapshot.get("account_id",[]))
        if len(expected)!=3:
            if manual:self.status.setText("Actualiza MT5 primero")
            return
        if "macro-corr" in self.jobs:return
        self.macro_requested=time.time()
        def done(row):
            if tuple(self.snapshot.get("account_id",[]))!=expected:return
            self.macro_cache=row;self.macro_at=time.time()
            if manual:self.store.event("macro_correlations",row);self.analysis.setPlainText(dump(row))
        self.submit("macro-corr",lambda:correlation_report(expected),done)
    def study(self):
        s=self.symbol.currentText();d=self.snapshot.get("symbols",{}).get(s,{});p,rev=self.core.profile(s);expected=tuple(self.snapshot.get("account_id",[]))
        if len(expected)!=3 or not d.get("bars"):self.status.setText("Actualiza MT5 primero");return
        cost=max(0,d["ask"]-d["bid"]);slip=self.demo_slip.value()*d.get("point",0)
        # Approximate conversion from USD per lot to price units using broker tick value.
        value=d.get("tick_value",0) if self.snapshot.get("currency")=="USD" else 0;commission=(self.demo_commission.value()+p.carry_usd_per_lot_day*p.carry_budget_days)*d.get("tick_size",0)/value if value>0 else None
        if commission is None:self.status.setText("Tick value no disponible para estimar costes");return
        def run():
            bars=research_history(s,p.frame,expected)
            return rolling_study(s,p,bars,cost,slip,commission)
        def done(row):
            if tuple(self.snapshot.get("account_id",[]))==expected and self.core.profile(s)[1]==rev:
                self.store.event("walk_forward",row);self.analysis.setPlainText(dump(row))
        self.submit("walk-forward",run,done)
    def sources(self):
        def done(b):self.depth.data=b;self.depth.update();self.feed.appendPlainText("Bybit: "+time.strftime("%H:%M:%S",time.localtime(b["time"])))
        self.submit("book",book,done);self.submit("news",news,lambda n:self.feed.appendPlainText(dump(n)))
    def refresh_chat_library(self):
        self.chat_library.clear();self.chat_library.addItem("Chat actual",self.conversations.id)
        for ident,row in sorted(self.conversations.archives.items(),key=lambda x:x[1]["stamp"],reverse=True):
            self.chat_library.addItem(row["title"],ident)
        for ident,row in sorted(self.conversations.trash.items(),key=lambda x:x[1]["stamp"],reverse=True):
            self.chat_library.addItem("Papelera: "+row["title"],ident)
    def redraw_chat(self):
        self.pending_chat=None;self.prompt.clear()
        self.history=list(self.conversations.turns);self.chat.clear()
        for role,txt in self.history:self.chat.appendPlainText(("Tú: " if role=="user" else "AKIRA: ")+txt)
        self.refresh_chat_library();self.clear_attachment()
    def new_chat(self):
        self.end_call();self.conversations.reset();self.redraw_chat()
    def open_saved_chat(self):
        ident=self.chat_library.currentData()
        if ident in self.conversations.archives:
            self.end_call();self.conversations.select(ident);self.redraw_chat()
    def trash_chat(self):
        ident=self.chat_library.currentData()
        if ident==self.conversations.id or ident in self.conversations.archives:
            self.end_call();self.conversations.discard(ident);self.redraw_chat()
    def restore_chat(self):
        ident=self.chat_library.currentData()
        if ident in self.conversations.trash:self.conversations.restore(ident);self.refresh_chat_library()
    def purge_chats(self):
        if QMessageBox.question(self,"Vaciar papelera","¿Eliminar definitivamente las conversaciones de la papelera local?")==QMessageBox.StandardButton.Yes:
            self.conversations.purge();self.refresh_chat_library()
    def attach_document(self):
        path,_=QFileDialog.getOpenFileName(self,"Adjuntar texto","", "Documentos (*.txt *.md *.csv *.json *.log *.docx *.pdf *.srt *.vtt)")
        if not path:return
        session=self.conversations.id
        def done(data):
            if session!=self.conversations.id:return
            self.attachment=data;self.attachment_label.setText(data["name"]+" · texto extraído (contexto limitado)")
        self.submit("attachment",lambda:extract_attachment(path),done)
    def clear_attachment(self):
        self.attachment=None
        if hasattr(self,"attachment_label"):self.attachment_label.setText("Sin adjunto")
    def assistant_context(self):
        snapshot=self.snapshot
        market={}
        for symbol,data in snapshot.get('symbols',{}).items():
            market[symbol]={k:data[k] for k in ('bid','ask','frame','tick_time','error') if k in data}
        return {"personality":self.personality.currentText(),"memory":self.conversations.memory,"mode":self.snapshot.get("account_mode","DISCONNECTED"),"risk":self.core.snapshot(),"account":(redact({k:v for k,v in snapshot.items() if k!="symbols"}) if self.privacy.isChecked() else {k:v for k,v in snapshot.items() if k!="symbols"}),"research":{s:self.research_evidence(s) for s in SYMBOLS},"market":market}
    def command(self,q):
        intent=parse_command(q)
        if intent is None:return False
        action,symbol=intent
        if action=="pause":
            self.pause.setChecked(True);self.chat.appendPlainText("AKIRA: nuevas entradas pausadas; la protección existente sigue activa.")
        elif action=="state":
            snap=self.snapshot
            self.chat.appendPlainText("AKIRA: "+dump({"estado":"MT5 leído" if snap else "MT5 sin lectura", "hora":snap.get("time"),"balance":snap.get("balance"),"equity":snap.get("equity"),"positions":snap.get("positions"),"orders":snap.get("orders"),"risk":self.core.snapshot()}))
        elif action in ("enable","disable"):
            profile,rev=self.core.profile(symbol)
            self.core.apply(symbol,replace(profile,enabled=action=="enable"),rev)
            self.profile_switches[symbol].setChecked(action=="enable");self.save()
            self.demo_proposals=[];self.demo_choice.clear();self.refresh()
            self.chat.appendPlainText("AKIRA: "+symbol+(" habilitado." if action=="enable" else " deshabilitado para nuevas entradas."))
        elif action=="research":
            self.research.tick(force=True);self.chat.appendPlainText("AKIRA: consulta de fuentes solicitada. El estado real aparecerá en Investigación.")
        elif action=="order":
            if symbol is None:
                active=[s for s in SYMBOLS if self.core.profile(s)[0].enabled]
                if len(active)!=1:
                    self.chat.appendPlainText("AKIRA: indica BTC u oro para preparar la orden.");return True
                symbol=active[0]
            if not self.demo.armed:
                self.chat.appendPlainText("AKIRA: autoriza primero la cuenta MT5 detectada; REAL requiere confirmación específica.");return True
            if self.auto_switch.isChecked():
                self.chat.appendPlainText("AKIRA: desactiva el piloto para una solicitud manual.");return True
            self.symbol.setCurrentText(symbol);self.prepare_demo()
            if not self.demo_proposals:
                self.chat.appendPlainText("AKIRA: no hay propuesta válida con los datos actuales. Actualizaré la lectura; revisa el diagnóstico.");self.refresh();return True
            self.chat.appendPlainText("AKIRA: candidato preparado. Confirma la orden concreta; requiere revisión IA y validación MT5.")
            self.demo_choice.setCurrentIndex(0);self.send_demo()
        return True
    def model_health(self,text):
        self.runtime_status.setText(text)
        process=self.runtime.proc
        self.model_ready=bool(self.runtime.ready and process is not None and process.poll() is None)
        self.model_badge.setText("IA: "+("Disponible" if self.model_ready else text.split(" · ")[0]))
        if self.model_ready and self.runtime.args:
            alias=self.runtime.args[self.runtime.args.index("--alias")+1]
            if self.model.text()!=alias:self.model.setText(alias)
        if "chat" not in self.jobs:self.chat_status.setText("AKIRA lista para conversar" if self.model_ready else text+" · puedes iniciar o reparar el motor en IA y voz")
    def require_model(self,label):
        if self.model_ready and self.runtime.ready and self.runtime.proc is not None and self.runtime.proc.poll() is None:return True
        if "runtime-start" in self.jobs or "model-selection" in self.jobs or self.runtime.proc is not None:
            label.setText("AKIRA está cargando. El mensaje se enviará cuando esté lista.")
            return False
        label.setText("Iniciando modelo incluido. Espera el estado Disponible.")
        self.start_preferred();return False
    def ask(self):
        q=self.prompt.text().strip()
        if not q or "chat" in self.jobs:return
        if not parse_command(q) and not personal_intent(q) and not self.require_model(self.chat_status):
            self.pending_chat=PendingMessage.create(q,self.conversations.id,self.attachment);return
        self.pending_chat=None
        if self.attachment and 'images' in self.attachment and not self.runtime.vision:
            self.chat_status.setText("Este adjunto necesita un modelo visual. Actívalo en IA y voz; tu mensaje se conserva.");return
        self.chat_status.setText("Solicitud enviada a AKIRA…")
        self.chat_session=self.conversations.id;self.last_chat_input=q;self.prompt.clear();self.chat.appendPlainText("Tú: "+q)
        if self.personal_command(q):return
        if q.lower().startswith("investiga:") or q.lower().startswith("busca en internet:"):
            self.ask_web(q.split(":",1)[1].strip(),q);return
        if self.command(q):return
        if q.lower().startswith("lee artículo:") or q.lower().startswith("lee articulo:"):
            url=q.split(":",1)[1].strip();model=self.model.text();session=self.conversations.id
            def done(a):
                if self.conversations.append(session,q,a):self.history=list(self.conversations.turns);self.chat.appendPlainText("AKIRA: "+a);self.chat_status.setText("Listo para conversar")
            self.submit("chat",lambda:local_chat("Resume los datos y límites del extracto oficial",{"passages":read_article(url)[:2100]},model)+"\nFuente: "+url,done);return
        context=self.assistant_context()
        images=()
        if self.attachment:
            if "images" in self.attachment:
                if not self.runtime.vision:self.status.setText("Modelo visual no activo");return
                images=tuple(self.attachment["images"]);context={"media":{"name":self.attachment["name"],"times":self.attachment["times"],"note":self.attachment["note"]}}
            else:context={"attachment":{"name":self.attachment["name"],"passages":passages(self.attachment["text"],q),"note":"Fragmentos seleccionados, no documento completo"},"personality":self.personality.currentText()}
        elif self.recall_switch.isChecked():
            context={"recall":recall(q,self.history,self.conversations.archives),**context}
        old=list(self.history);model=self.model.text();session=self.conversations.id;internet=self.internet_assistant.isChecked();self.save()
        def done(a):
            if self.conversations.append(session,q,a):self.history=list(self.conversations.turns);self.chat.appendPlainText("AKIRA: "+a);self.chat_status.setText("Listo para conversar")
        self.submit("chat",lambda:connected_answer(q,context,model,old,internet=internet,images=images),done)
    def ask_web(self,query,original):
        if not query:return
        if QMessageBox.question(self,"Búsqueda web","¿Enviar esta consulta a Wikipedia y al índice GDELT? No se envía información de cuenta automáticamente.")!=QMessageBox.StandardButton.Yes:return
        model=self.model.text();session=self.conversations.id
        def run():
            data=web_search(query)
            if not data["results"]:return "No se obtuvieron fuentes. "+dump(data["errors"])
            answer=local_chat(query+" Usa números de fuente y distingue extractos de titulares.",{"web_sources":web_evidence(data)},model)
            return answer+"\nFuentes consultadas:\n"+"\n".join(str(i+1)+". "+r["title"]+" — "+r["url"]+" ("+r["kind"]+")" for i,r in enumerate(data["results"][:3]))
        def done(answer):
            if self.conversations.append(session,original,answer):self.history=list(self.conversations.turns);self.chat.appendPlainText("AKIRA: "+answer)
        self.submit("chat",run,done)
    def audio_test(self):
        if any(k in self.jobs for k in ("call","voice")):return
        from PySide6.QtMultimedia import QMediaDevices,QAudioSource,QAudioFormat
        from array import array
        import math
        self.mic_id.refresh();self.speaker_id.refresh();inputs=QMediaDevices.audioInputs();outputs=QMediaDevices.audioOutputs()
        self.hardware_text.setPlainText(dump({"inputs":[{"name":d.description(),"id":bytes(d.id()).decode("utf-8",errors="replace")} for d in inputs],"outputs":[{"name":d.description(),"id":bytes(d.id()).decode("utf-8",errors="replace")} for d in outputs]}))
        if QMessageBox.question(self,"Prueba local de micrófono","¿Medir el nivel de audio durante 3 segundos sin guardarlo ni enviarlo a Internet?")!=QMessageBox.StandardButton.Yes:return
        if getattr(self,"mic_test",None):return
        from akira.local_audio import device_format,microphone_converter
        try:
            dev=self.mic_id.device();fmt=device_format(dev);convert=microphone_converter(fmt)
        except (RuntimeError,ValueError) as exc:
            self.partial_label.setText(str(exc));return
        source=QAudioSource(dev,fmt,self);stream=source.start();self.mic_test=source;levels=[]
        if stream is None:self.mic_test=None;source.deleteLater();return
        def read():
            raw=convert.feed(bytes(stream.readAll()));samples=array("h");samples.frombytes(raw[:len(raw)//2*2])
            if samples:
                rms=math.sqrt(sum(float(x)*x for x in samples)/len(samples))/32768;levels.append(rms)
                self.audio_level.emit(rms);self.partial_label.setText("RMS micrófono local: "+str(round(100*rms,1))+" %")
        stream.readyRead.connect(read)
        def finish():
            source.stop();source.deleteLater();self.mic_test=None;self.audio_level.emit(0.)
            self.partial_label.setText("Pico RMS prueba: "+str(round(100*max(levels,default=0),1))+" %")
        QTimer.singleShot(3000,finish)
    def configure_audio(self,inputs=True,outputs=True):
        if 'audio-check' in self.jobs:self.partial_label.setText("Espera a que termine la detección de voces.");return False
        if self.neural_switch.isChecked() and (not credential("AKIRA_AZURE_SPEECH_KEY","") or not credential("AKIRA_AZURE_SPEECH_REGION","")):
            self.partial_label.setText("Azure requiere clave y región. Configúralas en Sistema y privacidad o desactiva voz Azure para usar Windows.");return False
        if self.lang.currentText()=="AUTO" and not self.neural_switch.isChecked():
            self.partial_label.setText("Elige un idioma para mantener reconocimiento y voz local coherentes.");return False
        try:
            if inputs:self.mic_id.device()
            if outputs:self.speaker_id.device()
        except RuntimeError as exc:self.partial_label.setText(str(exc));return False
        self.speech.input_id=self.voice.input_id=self.mic_id.text().strip();self.speech.output_id=self.voice.output_id=self.speaker_id.text().strip();self.voice.on_level=self.audio_level.emit;self.save();return True
    def queue_native_voice(self,mode,payload,done):
        token=self.voice.request_token();self.submit('voice',lambda:self.voice.run(mode,payload,cancel=token),done)
    def refresh_voices(self,*args):
        selected=self.speech_voice.currentData() or self.options.get('native_voice','');self.speech_voice.clear()
        if self.neural_switch.isChecked():self.speech_voice.addItems(VOICES.get(self.lang.currentText(),[]))
        else:
            self.speech_voice.addItem("Automática por idioma (Windows)","")
            family=self.lang.currentText().split('-')[0].lower()
            for row in self.native_voices:
                if str(row.get('language','')).split('-')[0].lower()==family:self.speech_voice.addItem(str(row['name'])+' · '+str(row['language']),str(row['name']))
            index=self.speech_voice.findData(selected)
            if index>=0:self.speech_voice.setCurrentIndex(index)
    def interrupt_audio(self):
        if isinstance(self.call,DuplexCall):self.call.interrupt()
        else:self.stop_voice()
        self.partial_label.setText("Audio interrumpido")
    def speak(self):
        if "call" in self.jobs or "voice" in self.jobs or getattr(self,"mic_test",None):return
        if not self.configure_audio(inputs=False):return
        if self.history:
            text=self.history[-1][1];lang=self.lang.currentText();voice=self.speech_voice.currentText();rate=self.speech_rate.value()
            if self.neural_switch.isChecked():self.submit("voice",lambda:self.speech.speak(text,lang,voice,rate),lambda _:None)
            else:
                selected=self.speech_voice.currentData() or ""
                self.queue_native_voice("speak",{"text":text,"language":lang,"voice":selected,"rate":int(rate/2)},lambda _:None)
    def stop_voice(self):
        self.voice.stop();self.neural.stop();self.speech.stop()
    def listen(self):
        if "call" in self.jobs or "voice" in self.jobs or getattr(self,"mic_test",None):return
        if not self.configure_audio(outputs=False):return
        language=self.lang.currentText()
        if self.neural_switch.isChecked():
            if QMessageBox.question(self,"Reconocimiento neuronal","¿Enviar audio del micrófono a Azure Speech para transcribirlo?")!=QMessageBox.StandardButton.Yes:return
            self.submit("voice",lambda:self.speech.listen(language,self.speech_partial.emit),lambda v:self.prompt.setText(v))
        else:self.queue_native_voice("listen",{"language":language},lambda v:self.prompt.setText(v))
    def start_call(self):
        if "call" in self.jobs or (self.call and self.call.running) or "voice" in self.jobs or getattr(self,"mic_test",None):return
        if not self.configure_audio():return
        if not self.require_model(self.partial_label):return
        neural=self.neural_switch.isChecked();duplex=self.duplex_switch.isChecked()
        if duplex and (not neural or self.lang.currentText()=="AUTO"):
            self.partial_label.setText("Modo simultáneo requiere Azure e idioma fijo.");return
        notice=("¿Activar escucha continua y voz simultánea? Confirma que utilizas auriculares. Sin cancelación de eco. " if duplex else "¿Activar micrófono para llamada por turnos? ")+("Audio y texto se enviarán a Azure Speech." if neural else "Se utiliza reconocimiento local; el audio temporal se elimina al terminar cada turno.")+" Puedes detenerla en cualquier momento."
        if QMessageBox.question(self,"Micrófono",notice)!=QMessageBox.StandardButton.Yes:return
        model=self.model.text();language=self.lang.currentText();voice=self.speech_voice.currentText();rate=self.speech_rate.value();session=self.conversations.id
        local_voice=self.speech_voice.currentData() or ""
        listen=(lambda lang:self.speech.listen(lang,self.speech_partial.emit)) if neural else (lambda lang:self.voice.run("listen",{"language":lang},cancel=call.cancel))
        speak=(lambda text,lang:self.speech.speak(text,lang,voice,rate)) if neural else (lambda text,lang:self.voice.run("speak",{"text":text,"language":lang,"voice":local_voice,"rate":int(rate/2)},cancel=call.cancel))
        self.call_context=self.assistant_context();self.call_internet=self.internet_assistant.isChecked();self.call_context_time=time.monotonic()
        answer=lambda q,h:("Solicitud operativa recibida; revisa la confirmación o resultado en pantalla." if parse_command(q) or personal_intent(q) else connected_answer(q,self.call_context,model,h,internet=self.call_internet,cancel=call.cancel.is_set))
        def stream_answer(q,h,delta,cancel):
            if parse_command(q) or personal_intent(q):
                a=answer(q,h);delta(a);return a
            return connected_answer(q,self.call_context,model,h,internet=self.call_internet,on_delta=delta,cancel=cancel)
        self.call=DuplexCall(self.speech,answer,voice,rate,self.speech_partial.emit,stream_answer,self.audio_level.emit) if duplex else Call(listen,answer,speak,self.stop_voice)
        call=self.call
        def run_call():
            if not neural:
                from akira.whisper_local import available
                if not available():
                    installed=self.voice.devices();family=language.split("-")[0].lower()
                    if not any(str(x.get("language","")).lower().split("-")[0]==family for x in installed.get("recognizers",[])):raise RuntimeError("Falta el reconocedor local incluido; repara AKIRA o instala reconocimiento Windows")
            return call.run(language,self.call_state.emit,lambda q,a:self.call_turn.emit(session,q,a))
        self.submit("call",run_call,lambda text:self.call_label.setText(text))
    def end_call(self):
        if self.call:self.call.stop()
    def on_call_turn(self,session,q,a):
        if self.conversations.append(session,q,a):
            self.history=list(self.conversations.turns);self.chat.appendPlainText("Tú: "+q+"\nAKIRA: "+a)
            if personal_intent(q):self.personal_command(q)
            elif parse_command(q):
                if QMessageBox.question(self,"Confirmar comando de voz","Se reconoció: "+q+"\n¿Ejecutar esta instrucción por la interfaz autorizada?")==QMessageBox.StandardButton.Yes:self.command(q)
    def trust_path(self):
        root=Path(sys.executable).parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parent
        return root/"release_trust.json"
    def stage_update(self):
        trust=self.trust_path()
        if not trust.is_file():self.update_result.setPlainText("Canal no configurado");return
        def done(r):
            self.staged_upgrade=r;self.update_result.setPlainText(dump(r))
        self.submit("update-stage",lambda:stage_upgrade(self.store,trust,VERSION),done)
    def install_update(self):
        if not self.staged_upgrade:self.update_result.setPlainText("Prepara una actualización firmada primero.");return
        if self.updating or self.demo.armed or self.demo.uncertain or any(k.startswith("auto-") or k in ("demo-order","demo-arm","demo-disarm","protection","call") for k in self.jobs):
            self.update_result.setPlainText("Desautoriza la cuenta, termina llamada y espera a que acaben acciones operativas.");return
        if not self.snapshot or time.time()-self.snapshot.get("time",0)>30 or self.snapshot.get("orders") or self.snapshot.get("positions"):
            self.update_result.setPlainText("Se requiere lectura MT5 reciente y sin exposición. No cerraré operaciones automáticamente.");return
        if QMessageBox.question(self,"Instalar actualización", "¿Cerrar AKIRA e iniciar instalador firmado "+self.staged_upgrade["version"]+"? Se respaldará configuración, chat y registro local. No se modificará la cuenta MT5.")!=QMessageBox.StandardButton.Yes:return
        self.updating=True;self.auto.stop();self.pause.setChecked(True);self.cycle.stop();self.save()
        path=self.staged_upgrade["path"];trust=self.trust_path();frames={s:(self.core.profile(s)[0].frame,*self.core.profile(s)[0].extra_frames) for s in SYMBOLS}
        def run():
            fresh=market_snapshot(frames)
            if fresh.get("orders") or fresh.get("positions"):raise RuntimeError("Se detectó exposición antes de instalar")
            return launch_verified(path,trust,VERSION,self.store)
        def done(r):
            self.store.event("upgrade_started",r);self.exiting=True;self.close();QApplication.quit()
        self.submit("upgrade-install",run,done)
    def download_update(self):
        root=Path(sys.executable).parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parent
        trust=root/"release_trust.json"
        if not trust.is_file():self.update_result.setPlainText("No hay identidad del canal");return
        path,_=QFileDialog.getSaveFileName(self,"Guardar actualización verificada","AKIRA-update.exe","Ejecutable (*.exe)")
        if path:self.submit("update-download",lambda:download_channel(trust,VERSION,path),lambda r:self.update_result.setPlainText(dump(r)))
    def check_updates(self):
        root=Path(sys.executable).parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parent
        trust=root/"release_trust.json"
        if not trust.is_file():self.update_result.setPlainText("El canal aún no tiene identidad de confianza en esta compilación.");return
        self.submit("update",lambda:check_channel(trust,VERSION),lambda r:self.update_result.setPlainText(dump(r)))
    def current_experience(self):
        if self.experience and time.time()-self.experience_at<3600:return self.experience
        return None
    def learn_trades(self):
        self.refresh_experience(True)
    def refresh_experience(self,manual):
        expected=tuple(self.snapshot.get("account_id",[]))
        if len(expected)!=3:
            if manual:self.fin_text.setPlainText("Actualiza MT5 primero")
            return
        if "learn-trades" in self.jobs:return
        self.experience_requested=time.time()
        def done(data):
            if tuple(self.snapshot.get("account_id",[]))!=expected:return
            self.experience=data;self.experience_at=time.time()
            if manual:
                self.store.event("experience_report",data);self.fin_text.setPlainText(dump({k:v for k,v in data.items() if k!="rows"}))
            else:self.store.event("experience_refresh",{"groups":len(data["groups"]),"summary":data["summary"]})
        self.submit("learn-trades",lambda:learn(self.store,expected),done)
    def fetch_financial(self):
        expected=tuple(self.snapshot.get("account_id",[]))
        if len(expected)!=3:
            self.fin_text.setPlainText("Conecta la cuenta en Cuenta MT5 para consultar su historial.")
            return
        if "financial" in self.jobs:return
        days=int(self.fin_period.currentText());symbol=self.fin_symbol.currentText()
        self.report_attempt=(expected,days,symbol);self.report_attempt_at=time.monotonic()
        def done(r):
            if (tuple(self.snapshot.get("account_id",[])),int(self.fin_period.currentText()),self.fin_symbol.currentText())!=(expected,days,symbol):return
            self.financial=filter_report(r,symbol)
            for k,v in self.fin_metrics.items():v.setText(str(self.financial["summary"].get(k,"—")) if k=="deals" else f"{self.financial['summary'].get(k,0):,.2f} {self.financial['currency']}")
            self.fin_text.setPlainText(dump({k:v for k,v in self.financial.items() if k not in ("rows","other_cash_flows")}))
        self.submit("financial",lambda:financial_report(days,expected),done)
    def financial_xlsx(self):
        if not self.financial:return
        p,_=QFileDialog.getSaveFileName(self,"Exportar rendimiento","rendimiento.xlsx","Excel (*.xlsx)")
        if p:
            data=redact(self.financial) if self.privacy.isChecked() else self.financial;self.submit("financial-export",lambda:financial_excel(p,data),lambda _:self.status.setText("Informe financiero exportado"))
    def financial_pdf(self):
        if not self.financial:return
        p,_=QFileDialog.getSaveFileName(self,"Exportar rendimiento","rendimiento.pdf","PDF (*.pdf)")
        if p:
            printer=QPrinter();printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat);printer.setOutputFileName(p)
            doc=QTextDocument();doc.setHtml("<h1>AKIRA · Rendimiento confirmado MT5</h1><pre>"+html.escape(dump({k:v for k,v in self.financial.items() if k not in ("rows","other_cash_flows")}))+"</pre>");doc.print_(printer)
    def export_xlsx(self):
        p,_=QFileDialog.getSaveFileName(self,"Exportar","diagnostico.xlsx","Excel (*.xlsx)")
        if p:excel(p,redact(self.store.history()) if self.privacy.isChecked() else self.store.history())
    def export_pdf(self):
        p,_=QFileDialog.getSaveFileName(self,"Exportar","diagnostico.pdf","PDF (*.pdf)")
        if p:
            printer=QPrinter();printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat);printer.setOutputFileName(p)
            doc=QTextDocument();doc.setHtml("<h1>AKIRA "+VERSION+" · diagnóstico</h1><p>Evaluación, no resultados financieros reales.</p><pre>"+html.escape(dump(redact(self.store.history()) if self.privacy.isChecked() else self.store.history()))+"</pre>");doc.print_(printer)
    def showEvent(self,e):
        super().showEvent(e)
        if hasattr(self,'reference_controller'):self.reference_controller.timer.start()
    def closeEvent(self,e):
        self.flush_terminal()
        if self.background.isChecked() and not self.exiting and QSystemTrayIcon.isSystemTrayAvailable():
            self.end_call();self.stop_voice();self.tray.show();self.hide();e.ignore()
        else:
            self.reference_controller.timer.stop();self.auto.stop();self.core.pause(True);self.research_timer.stop();self.research.close();self.cycle.stop();self.protect_timer.stop();self.timer.stop();self.health_timer.stop();self.internet_timer.stop();self.runtime.stop();self.studio_surface.stop_media();self.liquidations.stop();self.end_call();self.stop_voice();self.pool.shutdown(wait=False,cancel_futures=True);self.ai_pool.shutdown(wait=False,cancel_futures=True);self.trade_pool.shutdown(wait=False,cancel_futures=True);self.protect_pool.shutdown(wait=False,cancel_futures=True);self.auto_pool.shutdown(wait=False,cancel_futures=True);self.save();e.accept()
    def exit_all(self):
        self.exiting=True;self.close();QApplication.quit()

def main():
    app=QApplication(sys.argv);install_brand(app)
    if "--self-check-voice" in sys.argv:
        from akira.voice_selfcheck import check
        print(dump(check()));return 0
    if "--self-check-model" in sys.argv:
        root=(Path(sys.executable).parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parent)/"components"
        exe=next((root/"cpu").rglob("llama-server.exe"));rt=LocalModel()
        try:
            rt.launch(exe,root/GEMMA_NAME,threads=4,context=2048,layers=0,slots=1);deadline=time.monotonic()+180
            while not rt.healthy():
                if rt.proc.poll() is not None or time.monotonic()>deadline:raise RuntimeError("Gemma incluido no arrancó")
                time.sleep(1)
            answer=local_chat("Hola, salúdame brevemente en español.",{"personality":"AMIGABLE"},GEMMA_NAME)
            assert isinstance(answer,str) and answer.strip()
        finally:rt.stop()
        return 0
    if '--self-check-assistant' in sys.argv:
        from akira.assistant_selfcheck import check
        check(Window,app);return 0
    if "--self-check" in sys.argv:
        import numpy as np
        import MetaTrader5 as mt5
        assert np.array([1,2]).sum()==3 and hasattr(mt5,"initialize")
        with tempfile.TemporaryDirectory() as d:
            w=Window(d);assert w.tabs.count()==15;assert w.tabs.tabText(6)=="Chat";assert w.preload.isChecked();assert w.studio_surface.pref['texture']=='Ninguna';assert "Rajdhani" in __import__("PySide6.QtGui",fromlist=["QFontDatabase"]).QFontDatabase.families();w.show();app.processEvents()
            for timer in (w.cycle,w.research_timer,w.protect_timer,w.internet_timer,w.health_timer):timer.stop()
            for i in range(w.tabs.count()):
                w.tabs.setCurrentIndex(i);app.processEvents();assert not w.tabs.currentWidget().grab().isNull()
                if "--capture-ui" in sys.argv:
                    target=Path(sys.argv[sys.argv.index("--capture-ui")+1]);target.mkdir(parents=True,exist_ok=True);assert w.grab().save(str(target/f"{i+1:02d}.png"))
            w.hide_amounts.setChecked(True);assert w.home_metrics["balance"].text()=="••••";w.hide_amounts.setChecked(False)
            from unittest.mock import patch
            sample={'days':90,'summary':{'n':4,'win_rate':.5,'profit_factor':1.25}}
            with patch.object(w,'current_experience',return_value=sample),patch.object(w,'mt5_connected',True):
                w.reference_controller.tick()
                assert [label.text() for label in w.reference_controller.closed_stats]==['4','50.0%','1.25']
                w.hide_amounts.setChecked(True);w.reference_controller.tick()
                assert all(label.text()=='••••' for label in w.reference_controller.closed_stats)
                w.hide_amounts.setChecked(False)
            w.reference_controller.tick()
            assert all(label.text()=='—' for label in w.reference_controller.closed_stats)
            with patch.object(w,'require_model',return_value=False):
                w.prompt.setText('Mensaje durante la carga');w.ask();assert w.pending_chat is not None
                w.prompt.setText('Mensaje editado');w.poll();assert w.pending_chat is None
                w.prompt.setText('Mensaje conservado');w.ask();assert w.pending_chat is not None
            w.model_ready=True
            with patch.object(w,'require_model',return_value=True),patch('__main__.connected_answer',return_value='Prueba de ruta completa'):
                w.poll()
                deadline=time.monotonic()+3
                while 'chat' in w.jobs and time.monotonic()<deadline:app.processEvents();w.poll();time.sleep(.01)
                assert any('Prueba de ruta completa' in text for role,text in w.conversations.turns if role=='assistant')
            w.model_ready=False;w.new_chat()
            w.options["pin"]=pin_hash("123456");w.hide_amounts.setChecked(True)
            with patch.object(QInputDialog,'getText',return_value=("000000",True)):w.hide_amounts.setChecked(False)
            assert w.hide_amounts.isChecked() and w.home_metrics["balance"].text()=="••••"
            with patch.object(QInputDialog,'getText',return_value=("123456",True)):w.hide_amounts.setChecked(False)
            assert not w.hide_amounts.isChecked();w.options.pop("pin",None)
            w.home_auto.setChecked(True);assert not w.home_auto.isChecked() and not w.auto_switch.isChecked() and not w.auto.enabled and not w.demo.armed
            w.native_voices=[{'name':'Microsoft Sabina','language':'es-MX'},{'name':'Microsoft Zira','language':'en-US'}];w.lang.setCurrentText('es-ES');w.refresh_voices();assert w.speech_voice.findData('Microsoft Sabina')>=0 and w.speech_voice.findData('Microsoft Zira')<0
            w.speech_voice.setCurrentIndex(w.speech_voice.findData('Microsoft Sabina'));w.save();assert w.options['native_voice']=='Microsoft Sabina'
            w.prompt.setText("Hola");assert not w.model_ready;w.home_brain.set_state("Hablando");w.home_brain.set_level(.4);w.home_brain.advance();assert not w.home_brain.grab().isNull()
            for shape in ("Samoyedo","Cerebro"):
                w.appearance.avatar_shape.setCurrentText(shape);app.processEvents()
                assert w.home_brain.avatar_shape==shape and w.brain.avatar_shape==shape
                assert not w.home_brain.grab().isNull()
            w.tabs.setCurrentIndex(0)
            brain=w.home_brain
            brain.set_state("Hablando");brain.set_level(0)
            quiet=brain.grab().toImage()
            assert brain.brain_surface.surface is not None and not brain.brain_surface.surface.isNull()
            skin_key=brain.brain_surface.surface.cacheKey()
            brain.set_level(.95);speaking=brain.grab().toImage()
            assert quiet!=speaking and brain.brain_surface.surface.cacheKey()==skin_key
            brain.set_state("En espera")
            for width in (900,1024,1440):
                w.resize(width,900);app.processEvents();app.processEvents()
                grid=w.home_metrics["balance"].parentWidget().parentWidget()
                # Each metric label belongs to its card, then to the responsive grid.
                assert isinstance(grid,ResponsiveGrid) and 1<=grid.columns<=6
                for cell in grid.cells:assert cell.geometry().width()>0
                if "--capture-ui" in sys.argv:
                    assert w.grab().save(str(target/f"inicio-{width}.png"))
            if '--capture-ui' in sys.argv:
                from tools.visual_fixture import apply as visual_fixture
                w.reference_controller.timer.stop();visual_fixture(w)
                for index,name in ((0,'fixture-inicio'),(1,'fixture-mercado'),(9,'fixture-informes'),(10,'fixture-rendimiento')):
                    w.tabs.setCurrentIndex(index);w.page_subtitle.setText('VALIDACIÓN VISUAL · DATOS SIMULADOS · SIN CONEXIÓN NI ÓRDENES');app.processEvents();assert w.grab().save(str(target/(name+'.png')))
            w.background.setChecked(False);w.close()
        return 0
    path=Path(os.environ.get("LOCALAPPDATA",str(Path.home())))/"AKIRA-CleanRoom-Preview"
    path.mkdir(parents=True,exist_ok=True)
    lock=QLockFile(str(path/"instance.lock"));lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.warning(None,"AKIRA","Ya hay una instancia activa. Abre la aplicación desde la bandeja.");return 1
    try:
        _,options=Store(path).load()
        if options.get("pin"):
            ok=False
            for _ in range(3):
                pin,entered=QInputDialog.getText(None,"AKIRA","PIN de apertura:",QLineEdit.EchoMode.Password)
                if not entered:return 1
                if verify_pin(pin,options["pin"]):ok=True;break
            if not ok:return 1
        w=Window(path);w.show();QTimer.singleShot(100,w.refresh);QTimer.singleShot(300,w.check_internet)
        QTimer.singleShot(500,w.start_preferred)
        QTimer.singleShot(700,w.check_native_audio)
        return app.exec()
    finally:lock.unlock()
if __name__=="__main__":sys.exit(main())


