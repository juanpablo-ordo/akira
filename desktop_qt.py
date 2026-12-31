"""AKIRA Studio native desktop. All displayed trading records come from the actor."""
from __future__ import annotations
import copy,html,json,os,re,sqlite3,sys,time
from datetime import datetime,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from PySide6.QtCore import Qt,QTimer,QSize,QUrl,QSettings,QSignalBlocker,QDate,QEvent,QLocale,QLockFile
from PySide6.QtGui import QFont,QFontDatabase,QIcon,QDesktopServices,QColor
from PySide6.QtWidgets import QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,QStackedWidget,QSplitter,QLineEdit,QComboBox,QTextBrowser,QPlainTextEdit,QListWidget,QListWidgetItem,QTabWidget,QScrollArea,QDialog,QDialogButtonBox,QFileDialog,QMessageBox,QInputDialog,QCheckBox,QDoubleSpinBox,QFormLayout,QProgressBar,QMenu,QDateEdit,QSystemTrayIcon
from studio_widgets import Card,Metric,DataTable,ActivityFeed,CandleChart,AvatarWidget,SignalWave,MicLevelWave,label,button,icon,INK,Toggle
from studio_presenter import human,rich_text,set_document,set_plain_document,frame_html,budget_summary,risk_dashboard,plan_summary,report_html,source_abstract,market_activity,INDICATORS
from studio_editors import ChoiceBox
from studio_background import BackgroundSurface
from studio_translations import Translator
from studio_controller import StudioController
from studio_interaction import FlowLayout,WheelGuard

NAV=('TRADING','OPERACIONES','CUENTA','ANÁLISIS','FUENTES','CHAT','AJUSTES','TERMINAL')
DETAILS=('Visión general del sistema y actividad en tiempo real','Gestión de órdenes pendientes y oportunidades del mercado','Cuenta, posiciones y control de riesgo','Lectura del mercado, confluencias y decisiones','Contenido realmente recibido y utilizado','Conversaciones, memoria y llamada','Personaliza el comportamiento y la apariencia','Registros, diagnóstico e informes')
GLYPHS=('trading','pending','account','analysis','sources','chat','settings','terminal')

def root_assets():
    return Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))

def number(value,digits=2):
    try:return QLocale().toString(float(value),'f',digits)
    except (ValueError,TypeError):return '—'

def when(value,config=None):
    if not value:return '—'
    try:
        stamp=datetime.fromisoformat(value.replace('Z','+00:00')) if isinstance(value,str) and '-' in value else datetime.fromtimestamp(float(value),timezone.utc)
        if stamp.tzinfo is None:stamp=stamp.replace(tzinfo=timezone.utc)
        return __import__('locale_time').LocaleTimeSettings.from_config(config).format(stamp.isoformat())
    except (ValueError,TypeError,OverflowError):return str(value or '—')[:19]


def stylesheet(studio):
    from studio_theme import palette_for
    p=palette_for(studio);accent=p['CYAN'];secondary=p['PINK'];scale=max(.6,min(1.6,int(studio.get('font_scale',100))/100))
    family=str(studio.get('font') or 'Rajdhani').replace('"','').replace(';','')
    alpha=155 if studio.get('wallpaper',{}).get('enabled') else 245
    if studio.get('panel_texture') in ('Órbitas','Panales','Retícula','Horizonte'):alpha=min(alpha,193)
    panel=QColor(p['PANEL']);card=QColor(p['CARD']);glow=max(0,min(100,int(studio.get('glow',65))))/100
    rgba=lambda color,a:f'rgba({color.red()},{color.green()},{color.blue()},{a})'
    border=QColor(p['LINE']);light=QColor(accent);border=QColor(round(border.red()*(1-glow*.4)+light.red()*glow*.4),round(border.green()*(1-glow*.4)+light.green()*glow*.4),round(border.blue()*(1-glow*.4)+light.blue()*glow*.4)).name()
    return f'''
    QWidget {{ color:#e8f3ff; font-family:"{family}"; font-weight:{700 if studio.get("font_bold") else 400}; font-size:{round(16*scale)}px; background:transparent; }}
    QMainWindow,QDialog {{ background:{p['BG']}; }}
    QFrame#sidebar {{ background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {rgba(panel.darker(160),242)},stop:1 {rgba(panel,235)}); border:1px solid {border}; border-radius:6px; }}
    QFrame#card {{ background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {rgba(card.darker(130),alpha)},stop:1 {rgba(panel.darker(150),max(150,alpha-12))}); border:1px solid {border}; border-radius:6px; }}
    QLabel {{ border:0;background:transparent; }} QLabel[role="title"] {{font-size:{round(25*scale)}px;font-weight:600;}}
    QLabel[role="cardTitle"] {{color:#eef5ff;font-size:{round(18*scale)}px;font-weight:600;}}
    QLabel[role="statusPill"] {{font-size:{round(12*scale)}px;border:1px solid #126070;border-radius:4px;padding:8px 10px;background:rgba(0,35,48,140);}}
    QLabel[role="metricName"] {{font-size:{round(13*scale)}px;color:#d6e8f7;}}
    QLabel[role="metric"] {{font-size:{round(26*scale)}px;font-weight:600;}}
    QLabel[role="brand"] {{font-size:36px;font-weight:600;color:{accent};letter-spacing:2px;}}
    QLabel[role="muted"],QLabel[role="micro"] {{color:#83adca;font-size:{round(14*scale)}px;}}
    QLabel[role="micro"] {{font-size:{round(12*scale)}px;}}
    QPushButton {{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 rgba(7,39,61,235),stop:1 rgba(2,18,32,235));border:1px solid #175674;border-radius:4px;padding:7px 12px;color:#bdeaff;font-weight:600;}}
    QPushButton:hover {{border-color:{accent};background:rgba(0,102,143,120);color:white;}}
    QPushButton:pressed {{background:rgba(0,157,202,180);}}
    QPushButton:checked {{border:1px solid {accent};background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #003b63,stop:1 #032039);color:white;}}
    QPushButton[kind="primary"] {{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {p['BLUE']},stop:1 {QColor(p['BLUE']).darker(140).name()});border:1px solid {accent};color:white;}}
    QPushButton[kind="danger"] {{border-color:{secondary};color:{secondary};}}
    QPushButton:disabled {{color:#436276;border-color:#153042;background:rgba(3,19,30,150);}}
    QPushButton[nav="true"] {{background:transparent;text-align:left;padding:10px 13px;min-height:25px;border-color:transparent;font-size:{round(16*scale)}px;}}
    QPushButton[nav="true"]:checked {{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #004169,stop:1 #002039);border:1px solid {accent};color:white;}}
    QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QPlainTextEdit,QTextBrowser,QListWidget {{background:rgba(1,17,31,205);border:1px solid #184d69;border-radius:9px;selection-background-color:#00658b;padding:6px;}}
    QLineEdit:focus,QComboBox:focus,QPlainTextEdit:focus {{border-color:{accent};}}
    QComboBox QAbstractItemView {{background:#041526;color:#e8f3ff;selection-background-color:#00658b;}}
    QComboBox::drop-down {{border:0;width:20px;}}
    QTabWidget::pane {{border:0;}}
    QTabBar::tab {{background:rgba(3,20,35,220);border:1px solid #174663;padding:7px 14px;margin-right:4px;}}
    QTabBar::tab:selected {{border-color:{accent};background:#04334b;color:{accent};}}
    QTableWidget {{background:transparent;alternate-background-color:rgba(0,28,47,170);border:0;selection-background-color:rgba(0,111,159,125);gridline-color:#123d55;}}
    QTableWidget::item {{padding:6px;border-bottom:1px solid rgba(20,64,86,130);}}
    QHeaderView::section {{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #052a42,stop:1 #031b2b);color:#b9dfff;border:0;border-bottom:1px solid #164864;padding:8px;font-size:{round(13*scale)}px;}}
    QTableCornerButton::section {{background:#031b2b;border:0;}}
    QScrollArea {{border:0;background:transparent;}} QScrollArea>QWidget>QWidget {{background:transparent;}}
    QScrollBar:vertical {{background:rgba(4,25,40,160);width:9px;border:0;}}QScrollBar::handle:vertical {{background:#156080;min-height:30px;border-radius:3px;}}
    QScrollBar:horizontal {{background:#041828;height:9px;}}QScrollBar::handle:horizontal {{background:#156080;min-width:30px;}}
    QScrollBar::add-line,QScrollBar::sub-line {{width:0;height:0;}}
    QSplitter::handle {{background:transparent;}}QSplitter::handle:hover {{background:#14607c;}}
    QCheckBox::indicator {{width:30px;height:17px;border:1px solid #24617c;background:#062336;border-radius:8px;}}
    QCheckBox::indicator:checked {{background:{accent};border-color:{accent};}}
    QProgressBar {{border:1px solid #164966;border-radius:4px;background:#062034;text-align:center;min-height:20px;max-height:24px;font-size:{round(14*scale)}px;}}
    QProgressBar::chunk {{background:{accent};border-radius:3px;}}
    QToolTip {{background:#041e32;color:#d7f5ff;border:1px solid {accent};padding:7px;}}
    QMenu {{background:#041526;border:1px solid #176886;}} QMenu::item {{padding:7px 22px;}}QMenu::item:selected {{background:#075375;}}
    '''


class StudioWindow(QMainWindow):
    def __init__(self,folder,preview=False,start_actor=True,controller=None):
        super().__init__();self.controller=controller or StudioController(folder,preview,start_actor);self.cfg=self.controller.cfg
        from studio059.gestures import GestureLibrary,Motion
        self.avatar_motion=Motion(GestureLibrary(self.controller.folder/'studio'))
        # Release the native widget tree on its Qt thread after closeEvent has
        # joined owned workers. Python cycles must not destroy it on a decoder.
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.tr=Translator(folder,self.cfg['studio']['language_ui'],self.cfg['studio'].get('language_pack',''));self.page_index=0;self.private=bool(self.cfg['desktop'].get('privacy',True))
        from privacy_guard import PrivacyPin
        self.privacy_pin=PrivacyPin(self.controller.folder/'state'/'privacy_pin.json')
        self.sensitive_field=None;self._revealed_identity=None;self._privacy_unlocked=False
        self.mobile=None
        self.privacy_timer=QTimer(self);self.privacy_timer.setSingleShot(True)  # No automatic PIN timeout
        # Owned, single-shot callbacks cannot outlive this native Qt window.
        self.chat_reaction_timer=QTimer(self);self.chat_reaction_timer.setSingleShot(True)
        self.chat_reaction_timer.timeout.connect(self.finish_chat_reaction)
        self.translation_timer=QTimer(self);self.translation_timer.setSingleShot(True)
        self.translation_timer.timeout.connect(self.translate_interface)
        self.mobile_refresh_timer=QTimer(self);self.mobile_refresh_timer.setSingleShot(True)
        self.mobile_refresh_timer.timeout.connect(self.refresh_mobile_devices)
        QApplication.instance().applicationStateChanged.connect(self.privacy_activation)
        QApplication.instance().installEventFilter(self)
        self._review_overrides={};self._stream_text="";self._logs_dirty=False;self._logs_at=0;self._render_interval=.4;self._timers=[];self._ai_due=0;self._render_at=0;self._snapshot_pending=None;self._model_status={};self._translating=False
        self.asset_root=root_assets();self.setWindowIcon(QIcon(str(self.asset_root/'assets/akira.ico')))
        for path in (self.asset_root/'assets/fonts').glob('*.ttf'):QFontDatabase.addApplicationFont(str(path))
        for path in (Path(folder)/'studio/fonts').glob('*'):
            if path.suffix.lower() in ('.ttf','.otf'):QFontDatabase.addApplicationFont(str(path))
        self.setMinimumSize(900,590);screen=QApplication.primaryScreen().availableGeometry();self.resize(min(1680,screen.width()-30),min(980,screen.height()-55))
        self.surface=BackgroundSurface();self.setCentralWidget(self.surface);outer=QHBoxLayout(self.surface);outer.setContentsMargins(12,12,12,10);outer.setSpacing(14)
        from akira_expressions import get_catalog
        from akira_live2d import AvatarDirector
        catalog=get_catalog(self.asset_root)
        self.director=AvatarDirector(catalog);self.avatars=[];self._dead_avatar_ids=set()
        self.build_sidebar(outer)
        main=QWidget();main_box=QVBoxLayout(main);main_box.setContentsMargins(0,0,0,0);main_box.setSpacing(11);outer.addWidget(main,1)
        self.build_header(main_box);self.build_metrics(main_box)
        self.mode_row=QHBoxLayout();self.mode_label=label('','muted');self.mode_label.setWordWrap(True);self.mode_row.addWidget(self.mode_label,1)
        self.mode_button=self.btn('ACTIVAR OPERATIVA',self.activate_execution,'','shield');self.mode_row.addWidget(self.mode_button);main_box.addLayout(self.mode_row)
        self.mt5_banner=QWidget();connection_row=QHBoxLayout(self.mt5_banner);connection_row.setContentsMargins(0,0,0,0)
        self.mt5_detail=label('','muted');self.mt5_detail.setWordWrap(True);connection_row.addWidget(self.mt5_detail,1)
        self.mt5_retry=button('',self.controller.reconnect_mt5,glyph='refresh')
        self.mt5_retry.setFixedWidth(45);self.mt5_retry.setToolTip('Detectar de nuevo el terminal MT5')
        self.mt5_retry.setAccessibleName('Detectar de nuevo el terminal MT5')
        connection_row.addWidget(self.mt5_retry);main_box.addWidget(self.mt5_banner)
        self.book=QStackedWidget();main_box.addWidget(self.book,1)
        self.tables=[];self.pages=[];self.build_home();self.build_pending();self.build_account();self.build_analysis();self.build_sources();self.build_chat();self.build_settings();self.build_terminal()
        self.wheel_guard=WheelGuard(self);self.wheel_guard.watch(self)
        self.statusBar().hide();self.apply_visual(self.cfg['studio']);self.navigate(0);self.render({})
        self.poll_timer=QTimer(self);self.poll_timer.setInterval(80);self.poll_timer.timeout.connect(self.poll);self.poll_timer.start()
        self.animation_timer=QTimer(self);self.animation_timer.setInterval(80);self.animation_timer.timeout.connect(self.animate);self.animation_timer.start()
        self._last_ui_tick=time.monotonic();self.ui_delays=[];self._last_history=None
        self._layout_file=QSettings(str(Path(folder)/'studio/window.ini'),QSettings.Format.IniFormat)
        from portal_editor import install
        install(self)
        saved=self._layout_file.value('geometry')
        if saved:
            self.restoreGeometry(saved)
            if not any(s.availableGeometry().intersects(self.frameGeometry()) for s in QApplication.screens()):self.move(QApplication.primaryScreen().availableGeometry().topLeft())
        for key in ('home_split','pending_split','account_split','analysis_split','sources_split','terminal_split'):
            split=getattr(self,key);state=self._layout_file.value(key)
            if state:split.restoreState(state)
        self.typing_timer=QTimer(self);self.typing_timer.setSingleShot(True);self.typing_timer.setInterval(1600);self.typing_timer.timeout.connect(lambda:self.director.publish('idle') if not self.controller.chat_busy else None)
        if start_actor:self.controller.start_services()

    def text(self,source):return self.tr.text(source)
    def lbl(self,source,role='body',color=None):return self.tr.bind(label('',role,color),source)
    def btn(self,source,callback=None,kind='',glyph=None):return self.tr.bind(button('',callback,kind,glyph),source)
    def card(self,title,glyph='',accent=''):
        card=Card('',glyph,accent);self.tr.bind(card.title,title);return card
    def page(self):
        page=QWidget();layout=QVBoxLayout(page);layout.setContentsMargins(0,0,0,0);layout.setSpacing(12)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QScrollArea.Shape.NoFrame);scroll.setWidget(page)
        self.book.addWidget(scroll);self.pages.append(page);return page,layout
    def split(self,layout,ratio=(3,2),vertical=False):
        splitter=QSplitter(Qt.Orientation.Vertical if vertical else Qt.Orientation.Horizontal);splitter.setChildrenCollapsible(False);splitter.setHandleWidth(12)
        for n in ratio:
            widget=QWidget();box=QVBoxLayout(widget);box.setContentsMargins(0,0,0,0);box.setSpacing(12);splitter.addWidget(widget)
        for i,value in enumerate(ratio):splitter.setStretchFactor(i,value)
        splitter.setSizes([value*500 for value in ratio])
        layout.addWidget(splitter,1);return splitter,[splitter.widget(i).layout() for i in range(len(ratio))]
    def table(self,columns):
        table=DataTable(columns);self.tables.append(table);table.setHorizontalHeaderLabels([self.text(t) for t in columns]);return table
    def avatar(self,parent,height=160):
        widget=AvatarWidget(self.director,self.asset_root,self.cfg['studio'].get('reduce_motion',False));widget.setMinimumWidth(140);widget.setMinimumHeight(height);widget.setMaximumHeight(height+12);parent.addWidget(widget)
        self.integrate_avatar(widget)
        return widget

    def integrate_avatar(self,widget):
        self._prune_avatars()
        self.avatars.append(widget)
        identity=id(widget)
        widget.destroyed.connect(lambda *_args,key=identity:self._forget_avatar(key))
        widget.fusion_root=self.controller.folder
        widget.fusion_window=self
        widget.avatar_motion=self.avatar_motion
        widget.enable_cortex()

    def _forget_avatar(self,identity):
        # QObject.destroyed runs inside Qt's native destructor. Retain Python
        # wrappers until the next ordinary UI operation, outside that stack.
        self._dead_avatar_ids.add(identity)
        for widget in list(self.director.listeners):
            if id(widget)==identity:self.director.listeners.discard(widget)

    def _prune_avatars(self):
        if self._dead_avatar_ids:
            self.avatars[:]=[widget for widget in self.avatars if id(widget) not in self._dead_avatar_ids]
            self._dead_avatar_ids.clear()

    def build_sidebar(self,outer):
        from PySide6.QtWidgets import QFrame
        self.sidebar=QFrame();self.sidebar.setObjectName('sidebar');self.sidebar.setFixedWidth(205);box=QVBoxLayout(self.sidebar);box.setContentsMargins(13,14,13,13);box.setSpacing(9)
        self.brand=label('AKIRA','brand');self.brand.setAlignment(Qt.AlignmentFlag.AlignCenter);self.brand.setWordWrap(True);box.addWidget(self.brand)
        box.addWidget(self.lbl('ASISTENTE · MT5','micro'))
        panel=self.card('','');panel.title.hide();panel.body.removeItem(panel.heading);panel.setFixedHeight(222);panel.body.setContentsMargins(6,7,6,9);self.avatar(panel.body,154)
        self.ai_label=label('IA · comprobando','body',INK['cyan']);self.ai_label.setAlignment(Qt.AlignmentFlag.AlignCenter);self.ai_label.setWordWrap(True);self.ai_label.setFixedHeight(38);panel.body.addWidget(self.ai_label);box.addWidget(panel)
        self.nav=[];scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        menu=QWidget();nav_box=QVBoxLayout(menu);nav_box.setContentsMargins(0,0,0,0);nav_box.setSpacing(5);scroll.setWidget(menu)
        for index,(name,glyph) in enumerate(zip(NAV,GLYPHS)):
            nav=self.btn(name,lambda _=False,i=index:self.navigate(i),glyph=glyph);nav.setCheckable(True);nav.setProperty('nav',True);nav.setMinimumHeight(36);nav_box.addWidget(nav);self.nav.append(nav)
            if index==2:nav.hide()
        nav_box.addStretch(1);box.addWidget(scroll,1);self.side_avatar_panel=panel
        self.connection_footer=label('● MT5 · esperando','body',INK['green']);box.addWidget(self.connection_footer)
        self.clock_label=label('','micro');self.clock_label.setWordWrap(True);box.addWidget(self.clock_label);outer.addWidget(self.sidebar)

    def build_header(self,layout):
        row=QHBoxLayout();row.setSpacing(12);self.page_title=label('','title');row.addWidget(self.page_title)
        self.page_description=label('','muted');row.addWidget(self.page_description,1)
        self.connection=label('● MT5','statusPill');row.addWidget(self.connection)
        self.account_badge=button('',self.toggle_privacy,glyph='eye');row.addWidget(self.account_badge)
        self.notice_button=button('',self.open_notices,glyph='bell');self.notice_button.setMaximumWidth(65);row.addWidget(self.notice_button);layout.addLayout(row)
    def build_metrics(self,layout):
        self.metrics_widget=QWidget();row=QGridLayout(self.metrics_widget);row.setContentsMargins(0,0,0,0);row.setSpacing(9);self.metrics_layout=row;self._metric_columns=6
        self.metrics={}
        for key,title,glyph,color,caption in [('balance','BALANCE','wallet','#e8f3ff','Capital actual'),('equity','PATRIMONIO','layers','#00ddff','Valor total'),('floating','FLOTANTE','chart','#00e8b5','Ganancia / pérdida'),('daily_net','P/L DEL DÍA','chart','#ff2585','Resultado de hoy'),('reserved_risk','RIESGO','shield','#ffc548','Riesgo reservado'),('cycle_ms','CICLO','bolt','#00ddff','Tiempo del motor')]:
            metric=Metric(self.text(title),glyph,color);self.tr.bind(metric.caption,caption);row.addWidget(metric,0,len(self.metrics));self.metrics[key]=metric
        self.metrics['reserved_risk'].name_label.setText('RIESGO POR ORDEN')
        self.risk_adjust=self.metrics['reserved_risk'].set_action('AJUSTAR',lambda:self.open_settings(1))
        layout.addWidget(self.metrics_widget)

    def build_home(self):
        _,layout=self.page()
        from research_screen import ResearchScreen
        self.monitor=ResearchScreen(self)
        layout.addWidget(self.monitor)
        self.home_split,(left,right)=self.split(layout,(2,1))
        activity=self.card('ACTIVIDAD EN TIEMPO REAL','trading');filters=FlowLayout()
        self.activity_filter=ChoiceBox();self.activity_filter.addItems(['TODOS','SISTEMA','TRADING','ANÁLISIS','AVISO','ERROR']);self.activity_filter.currentTextChanged.connect(self.render_logs);self.activity_filter.hide();self.activity_tabs=[]
        for title in ('TODOS','SISTEMA','TRADING','ANÁLISIS','AVISO','ERROR'):
            tab=self.btn(title,lambda _=False,t=title:self.activity_filter.setCurrentText(t));tab.setProperty('activity_filter',title);tab.setCheckable(True);tab.setChecked(title=='TODOS');filters.addWidget(tab);self.activity_tabs.append(tab)
        self.activity_filter.currentTextChanged.connect(lambda current:[b.setChecked(b.property('activity_filter')==current) for b in self.activity_tabs]);activity.body.addLayout(filters)
        self.activity=ActivityFeed();activity.body.addWidget(self.activity,1);self.activity_panel=activity
        self.activity_empty=label('Esperando actividad del sistema.','muted');self.activity_empty.setWordWrap(True);activity.body.addWidget(self.activity_empty);left.addWidget(activity,3)
        coverage=self.card('COBERTURA DE MERCADO','analysis');grid=QHBoxLayout();self.home_markets={}
        for symbol,title in [('BTCUSDm','Bitcoin'),('XAUUSDm','Oro')]:
            card=self.card(symbol,'bitcoin' if symbol.startswith('BTC') else 'gold');price=label('—','metric',INK['cyan']);card.body.addWidget(price);status=label('','muted');status.setWordWrap(True);card.body.addWidget(status);chart=CandleChart();chart.setMinimumHeight(88);card.body.addWidget(chart,1);grid.addWidget(card,1);self.home_markets[symbol]=(price,status,chart)
        coverage.body.addLayout(grid);left.addWidget(coverage,2)
        system=self.card('ESTADO DEL SISTEMA','shield');inside=QHBoxLayout();self.avatar(inside,140);self.system_text=label('','body');self.system_text.setWordWrap(True);inside.addWidget(self.system_text,2);system.body.addLayout(inside)
        self.system_connectivity=label('● MT5 sin verificar','muted');system.body.addWidget(self.system_connectivity)
        self.ai_probe=self.btn('COMPROBAR RESPUESTA DE IA',self.controller.check_ai_provider)
        self.ai_probe.setProperty('new_key','probe-home')
        system.body.addWidget(self.ai_probe)
        self.system_wave=SignalWave();self.system_wave.status_source='mt5'
        system.body.addWidget(self.system_wave);right.addWidget(system,3)
        quick=self.card('ACCIONES RÁPIDAS','bolt');grid=QGridLayout()
        for i,(title,callback,glyph) in enumerate([('DESCARGAR INFORME',self.export_report,'report'),('NUEVA REVISIÓN',self.verify_all,'refresh'),('ABRIR REGISTROS',lambda:self.navigate(7),'terminal')]):grid.addWidget(self.btn(title,callback,'primary' if i==0 else '',glyph),i//2,i%2)
        quick.body.addLayout(grid);right.addWidget(quick,1)
        # The bell menu provides alerts; no duplicate empty card.
        resource=self.card('ESTADO DEL MOTOR','bolt');self.resource_line=label('','muted');self.resource_line.setWordWrap(True);resource.body.addWidget(self.resource_line)
        self.resource_connectivity=label('● IA sin verificar','muted');resource.body.addWidget(self.resource_connectivity)
        self.resource_wave=SignalWave();self.resource_wave.status_source='ai'
        resource.body.addWidget(self.resource_wave);right.addWidget(resource,1)

        self._home_cards={'activity':(activity,3),'coverage':(coverage,2),
                          'system':(system,3),'quick':(quick,1),'resource':(resource,1)}

    def build_pending(self):
        _,layout=self.page();top=QHBoxLayout();self.pending_metrics={}
        for key,title,color in [('candidates','CANDIDATAS',INK['cyan']),('review','EN REVISIÓN',INK['amber']),('confirmed','CONFIRMADAS MT5',INK['green']),('rejected','DESCARTADAS',INK['pink'])]:
            metric=Metric(self.text(title),'pending',color);top.addWidget(metric,1);self.pending_metrics[key]=metric
        layout.addLayout(top);self.pending_split,(left,right)=self.split(layout,(3,2))
        filters=self.card('FILTROS Y BÚSQUEDA','pending');row=QHBoxLayout();self.pending_search=QLineEdit();self.pending_search.setPlaceholderText(self.text('Buscar símbolo, motivo…'));self.pending_search.textChanged.connect(self.render_pending);row.addWidget(self.pending_search,1)
        self.pending_symbol=ChoiceBox();self.pending_symbol.addItems(['ALL','BTCUSDm','XAUUSDm']);self.pending_symbol.currentTextChanged.connect(self.render_pending);row.addWidget(self.pending_symbol);filters.body.addLayout(row);left.addWidget(filters)
        strategy=self.card('ESTRATEGIA DE LA SESIÓN','analysis');controls=QHBoxLayout();self.strategy_selector=ChoiceBox()
        from strategy_lab import definitions
        self.strategy_definitions={row['id']:row for row in definitions()}
        from studio_guidance import title as strategy_title
        for row in self.strategy_definitions.values():self.strategy_selector.addItem(strategy_title(row),row['id'])
        config_entry=self.btn('CONFIGURAR ENTRADAS',lambda:self.open_settings(0))
        self.entry_state=label('Esperando a MT5','muted')
        self.entry_state.setWordWrap(True)
        strategy.body.addWidget(self.entry_state)
        config_entry.setProperty('new_key','entry-settings')
        controls.addWidget(config_entry)
        self.strategy_selector.setCurrentIndex(max(0,self.strategy_selector.findData((self.cfg.get('strategy_choice') or {}).get('selected','AKIRA_ADAPTATIVA'))));controls.addWidget(self.strategy_selector,1);controls.addWidget(self.btn('APLICAR ESTRATEGIA',self.apply_strategy,'primary'));strategy.body.addLayout(controls);self.strategy_description=QTextBrowser();self.strategy_description.setMinimumHeight(100);strategy.body.addWidget(self.strategy_description);self.strategy_selector.currentIndexChanged.connect(self.describe_strategy);self.describe_strategy();left.addWidget(strategy,2)
        card=self.card('CANDIDATAS Y PENDIENTES','pending');self.pending_table=self.table(['Símbolo','Tipo','Entrada','SL','TP','RR','Estado','Motivo / contexto']);self.pending_table.setColumnWidth(0,100);self.pending_table.setColumnWidth(7,300);self.pending_table.itemSelectionChanged.connect(self.pending_selected);card.body.addWidget(self.pending_table,1);left.addWidget(card,5)
        timeline=self.card('HISTORIAL DE LA IDEA','clock');self.pending_timeline=label('','muted');self.pending_timeline.setWordWrap(True);timeline.body.addWidget(self.pending_timeline);left.addWidget(timeline)
        detail=self.card('DETALLE DE LA IDEA','pending');self.pending_title=label('—','title');detail.body.addWidget(self.pending_title)
        levels=QHBoxLayout();self.pending_levels={}
        for key,title,color in [('entry','Entrada',INK['text']),('sl','SL',INK['pink']),('tp','TP',INK['green'])]:
            box=self.card(title);value=label('—','cardTitle',color);box.body.addWidget(value);levels.addWidget(box,1);self.pending_levels[key]=value
        detail.body.addLayout(levels)
        self.pending_detail_tabs=QTabWidget();self.pending_text=QTextBrowser();self.pending_chart=CandleChart();self.pending_evidence=QTextBrowser();self.pending_timeframes=QTextBrowser()
        for title,widget in [('TESIS',self.pending_text),('GRÁFICO',self.pending_chart),('TEMPORALIDADES',self.pending_timeframes),('RIESGO Y EVIDENCIA',self.pending_evidence)]:self.pending_detail_tabs.addTab(widget,self.text(title))
        detail.body.addWidget(self.pending_detail_tabs,1);self.pending_state=label('','muted');self.pending_state.setWordWrap(True);detail.body.addWidget(self.pending_state)
        note=label('La revisión IA es obligatoria antes de enviar o cambiar una propuesta automática. Debe corresponder a sus niveles, lote y evidencia actuales.','muted');note.setWordWrap(True);detail.body.addWidget(note)
        action=QGridLayout()
        for i,(title,callback,glyph) in enumerate([('REVISAR SELECCIONADA',self.verify_selected,'refresh'),('VERIFICAR EN MT5',lambda:self.navigate(3),'shield'),('RETIRAR PENDIENTE',self.cancel_selected,'pending')]):action.addWidget(self.btn(title,callback,'primary' if i==1 else '',glyph),i//2,i%2)
        detail.body.addLayout(action);right.addWidget(detail,1)
        self.build_operation_details(left,right)

    def build_account(self):
        _,layout=self.page();self.account_split,(left,right)=self.split(layout,(3,2))
        for title,attribute,columns in [('ÓRDENES PENDIENTES CONFIRMADAS EN MT5','orders',['Ticket','Símbolo','Tipo','Volumen','Entrada','SL','TP','Autor']),('POSICIONES ABIERTAS EN MT5','positions',['Ticket','Símbolo','Tipo','Volumen','Entrada','SL','TP','P/L','Autor']),('OPERACIONES Y AUDITORÍA','audit_table',['Hora','Símbolo','Tipo','Motivo / contexto'])]:
            card=self.card(title,'account');table=self.table(columns);setattr(self,attribute,table);card.body.addWidget(table,1);left.addWidget(card,1)
        budget=self.card('PRESUPUESTO Y LÍMITES','shield')
        self.budget_status=label('','muted');self.budget_status.setWordWrap(True);budget.body.addWidget(self.budget_status)
        self.budget_config=label('','body');self.budget_config.setWordWrap(True);budget.body.addWidget(self.budget_config)
        self.budget_limit_bar=QProgressBar();self.budget_limit_bar.setRange(0,100);self.budget_limit_bar.setFormat('%p% del capital habilitado');budget.body.addWidget(self.budget_limit_bar)
        self.budget_text=label('','body');self.budget_text.setWordWrap(True);budget.body.addWidget(self.budget_text)
        self.budget_bar=QProgressBar();self.budget_bar.setRange(0,100);self.budget_bar.setFormat('%p% del presupuesto en uso');budget.body.addWidget(self.budget_bar)
        self.budget_activity=label('','muted');self.budget_activity.setWordWrap(True);budget.body.addWidget(self.budget_activity)
        self.budget_reasons=self.btn('VER MOTIVOS POR ACTIVO',lambda:self.navigate(3));budget.body.addWidget(self.budget_reasons)
        budget.body.addWidget(self.btn('CAMBIAR LÍMITES',lambda:self.open_settings(1)));right.addWidget(budget)
        security=self.card('SEGURIDAD Y EJECUCIÓN','shield');self.security=QTextBrowser();security.body.addWidget(self.security,1);right.addWidget(security,2)

    def manage_fx(self):
        from fx_markets import major
        from settings import DEFAULT
        symbol = self.observe_name.text().strip()
        if not major(symbol):
            self.show_error('Indicá un par mayor de USD de MT5, por ejemplo EURUSDm, GBPUSDm o USDJPYm.')
            return
        if self.cfg['mode'] == 'trade':
            self.show_error('Pasá a Solo análisis antes de modificar la lista de divisas.')
            return
        active = self.cfg['symbols'].get(symbol,False)
        if not active and getattr(self,'verified_fx',None) != symbol:
            self.show_error('Primero analizá este símbolo M5 para comprobar el contrato del bróker.')
            return
        draft = copy.deepcopy(self.controller.cfg)
        profile = draft['instrument_risk'].get(symbol) or copy.deepcopy(DEFAULT['instrument_risk']['BTCUSDm'])
        previous = profile['risk_value'] if profile['risk_mode']=='money' else 0
        currency = (self.controller.view.get('account') or {}).get('currency','')
        cap, accepted = QInputDialog.getDouble(self,'Ciclo de '+symbol,
            f'Riesgo máximo por operación ({currency}). Ingresá 0 para desactivar el par.',
            previous,0,1000000,2)
        if not accepted or cap==0 and not active:
            return
        if cap:
            profile.update(risk_mode='money',risk_value=cap,lot_mode='automatic')
            draft['instrument_risk'][symbol]=profile
        draft['symbols'][symbol] = cap>0
        draft.dirty_paths.add('symbols.'+symbol)
        self.controller.save(draft)

    def set_chart_mode(self,chart,mode):
        chart.set_mode(mode)
        self.render_analysis()

    def observe_symbol(self):
        symbol = self.observe_name.text().strip()
        if symbol:
            self.observe_result.setText('Consultando ' + symbol + ' en MT5…')
            self.controller.request({'action':'observe_symbol', 'symbol':symbol})

    def build_analysis(self):
        _,layout=self.page();top=QHBoxLayout();self.timeframe=ChoiceBox();self.timeframe.addItems(['M1','M5','M15','M30','H1','H4','D1','W1']);self.timeframe.setCurrentText('H1');self.timeframe.currentTextChanged.connect(lambda:self.render_analysis());top.addWidget(self.timeframe);top.addStretch();top.addWidget(self.btn('ESTRATEGIAS',self.show_strategies,glyph='analysis'));top.addWidget(self.btn('ESTUDIO Y COMPARACIÓN',self.show_study,glyph='chart'));top.addWidget(self.btn('ACTUALIZAR',lambda:self.controller.request({'action':'refresh'}),glyph='refresh'));layout.addLayout(top)
        scan = QHBoxLayout()
        self.observe_name = QLineEdit()
        self.observe_name.setPlaceholderText('Símbolo exacto de MT5, p. ej. EURUSDm')
        self.observe_name.setMaxLength(32)
        scan.addWidget(self.observe_name)
        scan.addWidget(self.btn('ANALIZAR SÍMBOLO M5', self.observe_symbol, glyph='analysis'))
        scan.addWidget(self.btn('RIESGO Y CICLO DEL PAR', self.manage_fx, glyph='shield'))
        layout.addLayout(scan)
        self.studio_signals = QCheckBox('Estrategias integradas de Studio · ruptura, retroceso y runners')
        self.studio_signals.setToolTip('Experimental. Compiten con las candidatas clásicas bajo los límites vigentes. Guardá con APLICAR ESTRATEGIA.')
        self.studio_signals.setChecked(self.cfg['strategy'].get('studio_signals', False))
        layout.addWidget(self.studio_signals)
        self.observe_result = label('', 'muted')
        self.observe_result.setWordWrap(True)
        layout.addWidget(self.observe_result)
        self.applied_strategy=label('','muted');self.applied_strategy.setWordWrap(True);layout.addWidget(self.applied_strategy)
        control=self.card('CUENTA MT5, RIESGO Y ESTRATEGIA','shield')
        self.analysis_connection_status=label('Esperando cuenta y permisos de MT5','body')
        self.analysis_connection_status.setWordWrap(True);control.body.addWidget(self.analysis_connection_status)
        strategy_row=QHBoxLayout();self.analysis_strategy_selector=ChoiceBox()
        for definition in self.strategy_definitions.values():
            from studio_guidance import title as strategy_title
            self.analysis_strategy_selector.addItem(strategy_title(definition),definition['id'])
        self.analysis_strategy_selector.setCurrentIndex(self.strategy_selector.currentIndex())
        self.analysis_strategy_selector.currentIndexChanged.connect(self.strategy_selector.setCurrentIndex)
        self.strategy_selector.currentIndexChanged.connect(self.analysis_strategy_selector.setCurrentIndex)
        strategy_row.addWidget(self.analysis_strategy_selector,1)
        strategy_row.addWidget(self.btn('APLICAR ESTRATEGIA',self.apply_strategy,'primary'))
        control.body.addLayout(strategy_row)
        self.analysis_risk_status=label('Riesgo en espera de datos verificados','muted')
        self.analysis_risk_status.setWordWrap(True);control.body.addWidget(self.analysis_risk_status)
        action_row=QHBoxLayout()
        self.analysis_refresh=button('',self.controller.reconnect_mt5,glyph='refresh')
        self.analysis_refresh.setFixedWidth(45)
        self.analysis_refresh.setToolTip('Volver a detectar la cuenta de MT5')
        self.analysis_refresh.setAccessibleName('Volver a detectar la cuenta de MT5')
        action_row.addWidget(self.analysis_refresh)
        action_row.addWidget(self.btn('CAMBIAR LÍMITES',lambda:self.open_settings(1),glyph='shield'))
        control.body.addLayout(action_row);layout.addWidget(control)
        activity=QHBoxLayout();self.asset_activity_labels={}
        for symbol in ('BTCUSDm','XAUUSDm'):
            card=self.card('ORO' if symbol.startswith('XAU') else 'BITCOIN','gold' if symbol.startswith('XAU') else 'bitcoin')
            text=label('Esperando la primera evaluación','body');text.setWordWrap(True);text.setTextFormat(Qt.TextFormat.PlainText);card.body.addWidget(text);activity.addWidget(card,1);self.asset_activity_labels[symbol]=text
        layout.addLayout(activity)
        self.analysis_split,(left,right)=self.split(layout,(3,2));self.analysis_widgets={}
        for symbol in ('BTCUSDm','XAUUSDm'):
            card=self.card(symbol,'analysis');price=label('—','title');card.heading.addWidget(price)
            stats=self.table(['Indicador','Valor','Contexto']);stats.setMinimumHeight(250);stats.setMaximumHeight(430);card.body.addWidget(stats)
            modes=ChoiceBox()
            for title,key in (('Precio + RSI + MACD + ATR','Completo'),('Precio','Precio'),('RSI','rsi14'),('MACD','macd'),('ATR','atr14'),('ADX','adx14_simple'),('Volumen relativo','volume_ratio'),('Volumen','Volumen')):
                modes.addItem(title,key)
            card.body.addWidget(modes)
            chart=CandleChart();chart.set_mode('Completo');chart.setMinimumHeight(530);card.body.addWidget(chart,1)
            modes.currentIndexChanged.connect(lambda _=0,c=chart,m=modes:self.set_chart_mode(c,m.currentData()))
            legend=label('','muted');legend.setWordWrap(True);card.body.addWidget(legend)
            left.addWidget(card,1);self.analysis_widgets[symbol]=(price,stats,chart,legend)
        card=self.card('ESTADO Y ANTIGÜEDAD DE DATOS','clock');self.analysis_sources=self.table(['Fuente','Estado','Antigüedad','APORTE O MOTIVO']);card.body.addWidget(self.analysis_sources,1);right.addWidget(card,3)
        heat=self.card('MAPA DE LIQUIDEZ · MODELOS Y DATOS DE ORIGEN','chart')
        self.heatmap_scope=ChoiceBox();self.heatmap_scope.addItems(['Actual','Histórico']);self.heatmap_scope.currentTextChanged.connect(lambda:self.render_analysis());heat.body.addWidget(self.heatmap_scope)
        self.heatmap_table=self.table(['Activo','Zona de precio','Intensidad','Origen']);self.heatmap_table.setMinimumHeight(180);heat.body.addWidget(self.heatmap_table,1)
        self.heatmap_note=label('Mapa de actividad estimada por ticks de MT5.','muted');self.heatmap_note.setWordWrap(True);heat.body.addWidget(self.heatmap_note);right.addWidget(heat,2)
        decision=self.card('PROCESO DE DECISIÓN','shield');self.decision_text=QTextBrowser();decision.body.addWidget(self.decision_text,1);right.addWidget(decision,2)

    def build_operation_details(self,left,right):
        operations=self.card('ÓRDENES Y POSICIONES CONFIRMADAS','pending')
        self.analysis_orders=self.table(['Activo','Estado MT5','Entrada','SL','TP'])
        self.analysis_orders.setMinimumHeight(120);operations.body.addWidget(self.analysis_orders,1);right.addWidget(operations,2)
        pending=self.card('PENDIENTES: PROPUESTA, REVISIÓN Y MT5','pending')
        self.analysis_pending_table=self.table(['Símbolo','Sentido','Entrada','SL','TP','Etapa'])
        self.analysis_pending_table.setMinimumHeight(150);pending.body.addWidget(self.analysis_pending_table,1)
        self.analysis_pending_table.itemSelectionChanged.connect(self.analysis_pending_selected)
        self.analysis_pending_detail=label('Selecciona una propuesta para consultar su estado y motivos.','muted')
        self.analysis_pending_detail.setWordWrap(True);pending.body.addWidget(self.analysis_pending_detail)
        pending_actions=QHBoxLayout()
        pending_actions.addWidget(self.btn('REVISAR SELECCIONADA',self.verify_analysis_selected,'','refresh'))
        pending_actions.addWidget(self.btn('ENVIAR AL BRÓKER',self.send_analysis_selected,'primary','pending'))
        pending_actions.addWidget(self.btn('RETIRAR PENDIENTE',self.cancel_analysis_selected))
        pending.body.addLayout(pending_actions)
        left.addWidget(pending,2)
        positions_card=self.card('POSICIONES ABIERTAS EN MT5','account')
        self.analysis_positions_table=self.table(['Ticket','Símbolo','Sentido','Lote','SL','TP','P/L'])
        self.analysis_positions_table.setMinimumHeight(150);positions_card.body.addWidget(self.analysis_positions_table,1)
        close_actions=QHBoxLayout()
        close_actions.addWidget(self.btn('CERRAR SELECCIONADA',self.close_selected_position,'','stop'))
        close_actions.addWidget(self.btn('CERRAR TODAS LAS DE AKIRA',lambda:self.close_selected_position(all_owned=True),'','stop'))
        positions_card.body.addLayout(close_actions)
        right.addWidget(positions_card,2)

    def close_selected_position(self,*_,all_owned=False):
        view=self.controller.view
        from mt5_connection import account_identity
        account=account_identity(view.get('account') or {})
        revision=(view.get('configuration') or {}).get('revision',0)
        if not view.get('connected') or not account[0] or not account[1]:
            self.show_error('Conecta la cuenta de MT5 antes de cerrar posiciones.');return
        if all_owned:rows=[row for row in view.get('positions') or [] if row.get('owned')]
        else:
            row=self.analysis_positions_table.rows.get(self.analysis_positions_table.selected_key())
            rows=[row] if row and row.get('owned') else []
        if not rows:
            self.information('Cerrar posiciones','Selecciona una posición abierta de Akira.');return
        fields=('kind','ticket','symbol','magic','type','entry','sl','tp','volume','time')
        selected=[{key:row.get(key) for key in fields} for row in rows]
        details='\n'.join('#'+str(row['ticket'])+' · '+row['symbol'] for row in selected)
        if self.confirm('Cerrar posiciones de Akira','Se solicitará el cierre a mercado de estos tickets:\n'+details):
            self.controller.request({'action':'close_owned_positions','confirmed':True,
                                     'action_account':account,'action_revision':revision,'positions':selected})

    def show_calendar(self):
        from economic_calendar import describe
        from capital_guard import rules
        from locale_time import LocaleTimeSettings
        view=self.controller.view
        calendar=(view.get('research') or {}).get('economic_calendar')
        now=view.get('as_of_utc') or time.time()
        self.dialog_text('CALENDARIO ECONÓMICO',describe(calendar,rules(self.cfg),now,LocaleTimeSettings.from_config(self.cfg)))

    def build_sources(self):
        _,layout=self.page();self.sources_split,(left,right)=self.split(layout,(3,2));card=self.card('FUENTES EN TIEMPO REAL','sources')
        from live_panel import open_panel
        card.body.addWidget(self.btn('DIRECTOS Y ESTRATEGIAS',lambda:open_panel(self),'primary','analysis'))
        card.body.addWidget(self.btn('CALENDARIO ECONÓMICO',self.show_calendar,glyph='analysis'))
        card.body.addWidget(self.btn('ANÁLISIS AUTOMÁTICO',self.review_discovered_video,glyph='analysis'))
        self.source_search=QLineEdit();self.source_search.setPlaceholderText(self.text('Buscar fuente, tipo o descripción…'));self.source_search.textChanged.connect(self.render_sources);card.body.addWidget(self.source_search)
        self.source_table=self.table(['Estado','Fuente','Último intento','Último éxito','Antigüedad','Próxima consulta','APORTE O MOTIVO']);self.source_table.itemSelectionChanged.connect(self.source_selected);card.body.addWidget(self.source_table,1)
        card.body.addWidget(self.btn('ACTUALIZAR AHORA',lambda:self.controller.request({'action':'refresh_sources'}),glyph='refresh'));left.addWidget(card,1)
        state=self.card('QUÉ ESTÁ HACIENDO AKIRA','sources');self.avatar(state.body,150);self.research_status=label('','body');self.research_status.setWordWrap(True);state.body.addWidget(self.research_status);right.addWidget(state)
        context=self.card('CONTEXTO DE INVESTIGACIÓN','analysis');tabs=QTabWidget();self.source_detail=QTextBrowser();self.source_detail.setOpenExternalLinks(True);self.source_content=QTextBrowser();self.source_content.setOpenExternalLinks(True);tabs.addTab(self.source_detail,self.text('Estado'));tabs.addTab(self.source_content,self.text('Contenido y fuentes'));context.body.addWidget(tabs,1);right.addWidget(context,2)

    def build_chat(self):
        _,layout=self.page();split,panes=self.split(layout,(1,4));left,right=panes
        card=self.card('CONVERSACIONES','chat');card.body.addWidget(self.btn('NUEVO CHAT',self.new_chat,'primary','chat'));self.chat_list=QListWidget();self.chat_list.itemClicked.connect(self.select_chat);card.body.addWidget(self.chat_list,1)
        self.chat_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu);self.chat_list.customContextMenuRequested.connect(self.chat_menu)
        row=QHBoxLayout();row.addWidget(self.btn('MEMORIA',self.open_memories));row.addWidget(self.btn('PAPELERA',self.open_chat_trash));card.body.addLayout(row);left.addWidget(card,1)
        chat=self.card('CHAT CON AKIRA','chat');self.chat_card=chat;self.chat_status=label('','muted');self.chat_status.setWordWrap(True);chat.body.addWidget(self.chat_status)
        self.chat_view=QTextBrowser();self.chat_view.setOpenExternalLinks(True);chat.body.addWidget(self.chat_view,1)
        self.chat_progress=label('','muted');self.chat_progress.setWordWrap(True);chat.body.addWidget(self.chat_progress)
        self.chat_entry=QLineEdit();self.chat_entry.setPlaceholderText(self.text('Escribe tu mensaje…'));self.chat_entry.returnPressed.connect(self.send_chat);self.chat_entry.textEdited.connect(self.typing);chat.body.addWidget(self.chat_entry)
        row=FlowLayout()
        self.chat_retry=self.btn('REINTENTAR',self.retry_chat,'','refresh');self.chat_retry.hide();row.addWidget(self.chat_retry)
        self.chat_continue=self.btn('CONTINUAR',self.continue_chat);self.chat_continue.hide();row.addWidget(self.chat_continue)
        self.chat_send=self.btn('ENVIAR',self.send_chat,'primary','send');row.addWidget(self.chat_send);row.addWidget(self.btn('LLAMAR',self.open_call,'','phone'));row.addWidget(self.btn('DETENER',self.controller.cancel_chat));chat.body.addLayout(row)
        row=FlowLayout();row.addWidget(self.btn('ADJUNTAR',self.attach_file,'','file'));self.cloud_choice=QCheckBox('OpenAI opcional');self.cloud_choice.setChecked(False);self.cloud_choice.hide();self.repair_button=self.btn('REPARAR ASISTENTE',lambda:self.controller.repair_ai());row.addWidget(self.repair_button);row.addWidget(self.btn('MOTIVO Y REGISTRO',self.show_model_log));chat.body.addLayout(row);right.addWidget(chat,1)

    def build_settings(self):
        _,layout=self.page();from studio_settings_qt import SettingsPanel
        self.settings_panel=SettingsPanel(self);layout.addWidget(self.settings_panel,1)

    def build_terminal(self):
        _,layout=self.page();self.terminal_split,(left,right)=self.split(layout,(3,2));card=self.card('TERMINAL EN TIEMPO REAL','terminal')
        self.log_search=QLineEdit();self.log_search.setPlaceholderText(self.text('Buscar en registros…'));self.log_search.textChanged.connect(self.render_logs);card.body.addWidget(self.log_search)
        self.terminal_table=self.table(['Hora','Módulo','Estado','Motivo / contexto']);self.terminal_table.setColumnWidth(3,420);card.body.addWidget(self.terminal_table,1);left.addWidget(card,1)
        report=self.card('GENERACIÓN DE INFORMES','report');row=QHBoxLayout();self.report_format=ChoiceBox();self.report_format.addItems(['PDF','Excel']);self.report_period=ChoiceBox()
        for hours,name in ((24,'Últimas 24 horas'),(168,'Últimos 7 días'),(720,'Últimos 30 días'),(0,'Fechas personalizadas')):self.report_period.addItem(self.text(name),hours)
        row.addWidget(self.report_format);row.addWidget(self.report_period);report.body.addLayout(row)
        from locale_time import LocaleTimeSettings
        today=LocaleTimeSettings.from_config(self.cfg).now().date()
        local_day=QDate(today.year,today.month,today.day)
        filters=QFormLayout();self.report_start=QDateEdit(local_day.addDays(-1));self.report_end=QDateEdit(local_day)
        for widget in (self.report_start,self.report_end):
            widget.setCalendarPopup(True);widget.setEnabled(False)
        filters.addRow(self.text('Desde'),self.report_start);filters.addRow(self.text('Hasta'),self.report_end)
        self.report_fields={}
        from strategy_lab import definitions as strategy_options
        report_options={
            'symbol':('Símbolo',[(s,s) for s in self.cfg['symbols']]),
            'strategy':('Estrategia',[(row['id'],row['name']) for row in strategy_options()]),
            'side':('Dirección',[('BUY','Compra'),('SELL','Venta')]),
            'operation':('Tipo de evento',[('open','Colocación'),('close','Cierre'),('protect','Protección'),
                                         ('cancel','Retiro'),('modify_order','Modificación'),('pending_decision','Decisión de entrada')]),
            'state':('Estado',[('PROPOSED','Propuesta'),('CONFIRMED_MT5','Confirmada por MT5'),
                               ('PENDING_MT5_RECONCILIATION','Solicitud sin confirmar'),('NO ENVIADA','No enviada')]),
        }
        for key,(title,options) in report_options.items():
            field=ChoiceBox();field.addItem(self.text('Todos'),'')
            for code,text in options:field.addItem(self.text(text),code)
            filters.addRow(self.text(title),field);self.report_fields[key]=field
        report.body.addLayout(filters);self.report_period.currentIndexChanged.connect(self.report_period_changed)
        report.body.addWidget(self.btn('Actualizar vista previa',self.capture_report_preview))
        report.body.addWidget(self.btn('DESCARGAR INFORME',self.export_report,'primary','report'))
        report.body.addWidget(self.btn('DESCARGAR DIAGNÓSTICO',self.export_diagnostic,glyph='file'));self.report_preview=QTextBrowser()
        self._report_model=None;self._report_key=None
        report.body.addWidget(self.report_preview,1);right.addWidget(report,1)

    def report_period_changed(self,*_):
        custom=self.report_period.currentData()==0
        self.report_start.setEnabled(custom);self.report_end.setEnabled(custom)
    def report_request(self):
        from report_filter import ReportFilter
        fields={name:widget.currentData() for name,widget in self.report_fields.items()}
        hours=self.report_period.currentData()
        if hours==0:
            start=self.report_start.date().toString('yyyy-MM-dd')
            end=self.report_end.date().toString('yyyy-MM-dd')
            from locale_time import LocaleTimeSettings
            chosen=ReportFilter.dates(start,end,LocaleTimeSettings.from_config(self.cfg).timezone,**fields)
        else:chosen=fields if any(fields.values()) else None
        return hours,chosen,self.private
    def capture_report_preview(self):
        try:request=self.report_request()
        except ValueError as error:self.show_error(str(error));return
        def prepare():
            hours,scope,hidden=request
            model=self.controller.capture_report(hours,scope,hidden)
            return {'request':request,'model':model,'text':report_html(model)}
        self.controller.job('report_preview',prepare,'report_preview')

    def navigate(self,index):
        self.page_index=index;self.book.setCurrentIndex(index)
        for i,nav in enumerate(self.nav):nav.setChecked(i==index)
        self.page_title.setText(self.text(NAV[index]));self.page_description.setText(self.text(DETAILS[index]));self.responsive()
        for shortcut in getattr(self,'_pins',{}).values():shortcut.sync()
        if index==5:self.render_chat()
        if index in (0,7):self._logs_dirty=True
        if self.controller.view:self.render(self.controller.view)
    def open_settings(self,index=0):self.navigate(6);self.settings_panel.tabs.setCurrentIndex(index)
    def responsive(self):
        narrow=self.width()<1250;self.sidebar.setFixedWidth(166 if narrow else 205)
        self.page_description.setVisible(self.width()>1450)
        self.metrics_widget.setVisible(self.page_index in (0,2,3))
        scale=int(getattr(self,'_visual_studio',self.cfg['studio']).get('font_scale',100))/100
        columns=2 if self.width()<1100*scale else 3 if self.width()<1650*scale else 6
        if columns!=self._metric_columns:
            for i,metric in enumerate(self.metrics.values()):self.metrics_layout.removeWidget(metric);self.metrics_layout.addWidget(metric,i//columns,i%columns)
            self._metric_columns=columns
        compact=self.height()<820
        self.avatars[0].setMinimumHeight(110 if compact else 175);self.avatars[0].setMaximumHeight(130 if compact else 205);self.side_avatar_panel.setMaximumHeight(180 if compact else 260)
        orientation=Qt.Orientation.Vertical if self.width()<1100 else Qt.Orientation.Horizontal
        for name in ('home_split','pending_split','account_split','analysis_split','sources_split','terminal_split'):
            split=getattr(self,name,None)
            if split and split.orientation()!=orientation:split.setOrientation(orientation);split.setSizes([500,350])
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'metrics_widget'):self.responsive()
    def wheelEvent(self,event):
        if hasattr(self,'wheel_guard') and self.wheel_guard.send(self.book.currentWidget(),event):return
        super().wheelEvent(event)
    def showEvent(self,event):
        super().showEvent(event)
        if self.windowHandle() and not getattr(self,'_monitor_hook',False):
            self._monitor_hook=True;self.windowHandle().screenChanged.connect(self.monitor_changed);self.monitor_changed(self.screen())
        if not getattr(self,'_initial_split_done',False):
            self._initial_split_done=True
            if self._layout_file.value('layout_revision')!='7':
                QTimer.singleShot(0,lambda:self.home_split.setSizes([960,480]))
                self._layout_file.setValue('layout_revision','7')
    def monitor_changed(self,screen):
        previous=getattr(self,'_monitor',None)
        if previous:
            try:previous.refreshRateChanged.disconnect(self.monitor_rate)
            except (RuntimeError,TypeError):pass
        self._monitor=screen
        if screen:screen.refreshRateChanged.connect(self.monitor_rate)
        self.monitor_rate()
    def monitor_rate(self,*args):
        if self.surface.config.get('enabled'):self.surface._resize.start()

    def apply_visual(self,studio,desktop=None):
        from resource_optimizer import effective_desktop
        self._visual_studio=copy.deepcopy(studio)
        language=str(studio.get('language_ui') or 'es').split('-')[0]
        country=str((self.cfg.get('locale') or {}).get('country') or 'GT').upper()
        QLocale.setDefault(QLocale(language+'_'+country))
        sheet=stylesheet(studio)
        if sheet!=getattr(self,'_sheet',None):self.setStyleSheet(sheet);self._sheet=sheet
        # Release identity is not a user-selectable skin or legacy branch name.
        from akira_version import DISPLAY_VERSION
        brand='AKIRA '+DISPLAY_VERSION
        self.brand.setText(brand)
        QApplication.instance().setApplicationDisplayName(brand)
        self.setWindowTitle(brand);desktop=effective_desktop(desktop or self.controller.cfg.get('desktop'));wallpaper=copy.deepcopy(studio.get('wallpaper') or {});profile=desktop.get('performance_profile','Equilibrado');self._render_interval=.8 if profile=='Ahorro de energía' else .3 if profile=='Rendimiento' else .7
        self._saving_ui=profile=='Ahorro de energía';self._visual_studio_profile=profile
        for wave in self.findChildren(SignalWave):wave.set_saving(self._saving_ui or bool(studio.get('reduce_motion')))
        if profile=='Ahorro de energía':wallpaper.update(fps=min(3,wallpaper.get('fps',30)),quality=min(50,wallpaper.get('quality',70)),max_cpu_percent=min(5,wallpaper.get('max_cpu_percent',10)))
        if desktop.get('low_resource_active') and wallpaper.get('type',wallpaper.get('kind')) in ('video','gif'):
            wallpaper['enabled']=False
        self.surface.configure(wallpaper,studio.get('accent','#00ddff'),studio.get('secondary','#ff2585'),studio)
        locale=studio.get('language_ui','es')
        if self.tr.locale!=locale or self.tr.pack!=studio.get('language_pack',''):
            self.tr.change(locale,studio.get('language_pack',''));self.retranslate()
            if not self.controller.preview and locale.split('-')[0]!='es':self.translation_timer.start(600)
        self.chat_card.title.setText(self.text('CHAT CON AKIRA'))
        self._prune_avatars()
        for avatar in self.avatars:
            avatar.reduce_motion=bool(studio.get('reduce_motion')) or bool(desktop.get('low_resource_active'))
            avatar.update_cortex()
        scale=int(studio.get('font_scale',100))/100
        for metric in [*self.metrics.values(),*self.pending_metrics.values()]:metric.setMinimumHeight(round(90*scale));metric.setMaximumHeight(round(130*scale))
        self.responsive()
        if hasattr(self,'settings_panel'):self.settings_panel.refresh_resources_preview(desktop)
    def retranslate(self):
        self.page_title.setText(self.text(NAV[self.page_index]));self.page_description.setText(self.text(DETAILS[self.page_index]))
        for name,widget in getattr(self,'call_buttons',{}).items():
            widget.setText('');widget.setAccessibleName(self.text(name));widget.setToolTip(self.text(name))
        for table in self.tables:table.setHorizontalHeaderLabels([self.text(t) for t in table.columns])
        self.settings_panel.retranslate()
        for key,title in [('balance','BALANCE'),('equity','PATRIMONIO'),('floating','FLOTANTE'),('daily_net','P/L DEL DÍA'),('reserved_risk','RIESGO POR ORDEN'),('cycle_ms','CICLO')]:self.metrics[key].name_label.setText(self.text(title))
    def set_avatar(self,config):
        self._prune_avatars()
        from akira_expressions import get_catalog
        self.director.catalog=get_catalog(self.asset_root)
        self.director.selected=self.director.catalog.choose(self.director.expression);self.director.publish('idle',force=True)
        for avatar in self.avatars:avatar.cache.clear();avatar._receive(self.director.expression,self.director.selected)

    def animate(self):
        if self.isMinimized() or not self.isVisible():
            for avatar in self.avatars:
                if hasattr(avatar,'cortex'):avatar.cortex.timer.stop()
            self.animation_timer.setInterval(750);return
        for avatar in self.avatars:
            brain=getattr(avatar,'cortex',None)
            if not brain:continue
            if avatar.reduce_motion or not brain.isVisible():
                if brain.timer.isActive():brain.timer.stop()
                continue
            # Protect interaction latency, especially when two rigs are visible.
            cap=5 if self._saving_ui else 18 if self._visual_studio_profile=='Rendimiento' else 10
            if not self.isActiveWindow():cap=min(cap,2)
            if not (self.director.playing or self.director.loading or self.director.interacting):
                cap=min(cap,2 if self._saving_ui else 4)
            if self.ui_delays and sum(self.ui_delays[-5:])/min(5,len(self.ui_delays))>60:cap=5
            target=min(cap,getattr(brain,'requested_fps',24))
            if brain.timer.interval()!=round(1000/target):brain.set_fps(target)
            if not brain.timer.isActive():brain.timer.start()
        self.director.refresh()
        # Saving mode is a power policy, not a cosmetics-only animation rate.
        # A pending blink from another state must not keep refreshing at 20 FPS
        # when AKIRA is idle; keep speech/loading states responsive.
        if self._saving_ui and not (self.director.loading or self.director.playing):
            self.director.blink_frame=None
            self.animation_timer.setInterval(500)
            return
        active=self.director.loading or self.director.playing or self.director.blink_frame is not None
        self.animation_timer.setInterval(50 if self.director.blink_frame is not None else (250 if self._saving_ui else 125) if active else max(50,min(500,int((self.director._next_blink-time.monotonic())*1000))))
    def poll(self):
        self._prune_avatars()
        now=time.monotonic();delay=max(0,now-getattr(self,'_last_ui_tick',now)-self.poll_timer.interval()/1000);self._last_ui_tick=now
        from resource_optimizer import ui_poll_ms
        desired=ui_poll_ms(self.controller.cfg,self.isMinimized() or not self.isVisible(),self.controller.chat_busy)
        if self.poll_timer.interval()!=desired:self.poll_timer.setInterval(desired)
        self.ui_delays.append(delay*1000)
        if len(self.ui_delays)>1000:self.ui_delays=self.ui_delays[-1000:]
        for event in self.controller.poll():self.handle_event(event)
        if self._snapshot_pending is not None and not self.isMinimized() and now-self._render_at>=self._render_interval:
            view=self._snapshot_pending;self._snapshot_pending=None;self._render_at=now;self.render(view)
        if self._logs_dirty and self.page_index in (0,7) and not self.isMinimized() and now-self._logs_at>=.8:self.render_logs(visible_only=True);self._logs_dirty=False;self._logs_at=now
        if getattr(self,'_pins',None) and not self.isMinimized() and now>=getattr(self,'_pin_due',0):
            self._pin_due=now+.3
            for shortcut in self._pins.values():shortcut.sync()
        if now>=self._ai_due:
            self._ai_due=now+1
            status={'ready':False,'phase':'DISABLED','detail':'Vista previa · sin modelo conectado'} if self.controller.preview else self.controller.assistant.local_ai_status()
            self._model_status=status
            self.ai_probe.setEnabled(not self.controller.preview and not self.controller.chat_busy and
                not getattr(self.controller.assistant,'_repair_loading',False) and 'check_ai_provider' not in self.controller._jobs)
            self.ai_probe.setToolTip(str(status.get('detail','')))
            if self.controller.view and not self._snapshot_pending and not self.isMinimized() and self.page_index==0 and getattr(self,'_last_phase',None)!=status.get('phase'):
                self.render(self.controller.view)
            self._last_phase=status.get('phase')
            self.repair_button.setVisible(not self.controller.preview and status.get('phase') in ('FAILED','MISSING','ERROR'))
            self.notice_button.setText(str(self.controller.notices.unread()))
            if now>=getattr(self,'_resource_due',0):
                self._resource_due=now+(5 if self.isMinimized() else 2)
                self.controller.collect_resources(getattr(self.surface.worker,'process',None))
            if self.surface.worker and not self.isMinimized() and self.isVisible() and len(self.ui_delays)>=5:
                recent=self.ui_delays[-10:]
                self.surface.worker.adjust_for_ui_delay(sum(recent)/len(recent))
            stats=getattr(self.surface.worker,'status',{}) or self.surface.media_status
            if stats:
                state=str(stats.get('state',''));self.settings_panel.wallpaper_status.setText(state+' · '+str(stats.get('effective_fps','—'))+' FPS · '+number(stats.get('decoder_ram_mb'),1)+' MB · '+('CPU limitada por Windows' if stats.get('cpu_hard_limit') else 'CPU con control adaptativo')+('\n'+str(stats['error']) if stats.get('error') else ''))
            else:self.settings_panel.wallpaper_status.setText(self.text('Original'))
        self.sync_chat_activity()

    def sync_chat_activity(self):
        from conversation_core import presentation,activity_presentation
        state=self.controller.assistant.conversation.snapshot();busy=self.controller.chat_busy
        shown=presentation(state,self._model_status,busy);self.chat_status.setText(self.text(shown['label']))
        activity=activity_presentation(state,self._model_status,self.controller.view,getattr(self.controller,'last_snapshot_at',0),busy)
        self.ai_label.setText('● '+self.text(activity['label']));self.ai_label.setToolTip(self.text('Actividad del motor y de la conversación. Estado del chat: ')+self.text(shown['label']))
        if busy or state.get('active'):
            self._conversation_progress=True
            self.director.interaction(True);self.director.busy(shown['loading']);self.director.publish(shown['expression'],'conversación')
            if state.get('started') and shown['loading']:self.chat_progress.setText(shown['label']+' · '+str(max(0,round(time.monotonic()-state['started'])))+' s')
            elif not shown['loading']:self.chat_progress.setText('')
            self.chat_retry.hide()
            self.chat_continue.hide()
        else:
            if getattr(self,'_conversation_progress',False):self.chat_progress.setText('');self._conversation_progress=False
            if time.monotonic()>=getattr(self,'_avatar_reaction_until',0):
                self.director.interaction(False);self.director.busy(False)
                if state.get('phase')=='ERROR':self.director.publish('alert','respuesta interrumpida')
                elif activity['expression']=='waiting':self.director.publish('waiting','estado del motor')

    def media_permission(self,request):
        if not request.active():
            return
        box=QMessageBox(self)
        box.setWindowTitle('AKIRA · Permiso por una sola vez')
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText('¿Qué me autorizas a hacer con este vídeo?\n'+request.url)
        box.setInformativeText('Analizar descarga una copia temporal de hasta 120 MB. Usaré Whisper para muestras de audio y, si está disponible, Ollama local para seis imágenes. Puede descargarse el modelo de voz. El resumen queda en el chat. Abrir solo muestra el enlace en tu navegador. No leeré tu pantalla ni tus otras pestañas.')
        inspect=box.addButton('Analizar localmente',QMessageBox.ButtonRole.AcceptRole)
        browser=box.addButton('Solo abrir enlace',QMessageBox.ButtonRole.ActionRole)
        deny=box.addButton('Denegar',QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(deny)
        box.setEscapeButton(deny)
        timer=QTimer(box)
        timer.timeout.connect(lambda:None if request.active() else box.reject())
        timer.start(250)
        def finished(_):
            timer.stop()
            choice=box.clickedButton()
            action='inspect' if choice is inspect else 'open' if choice is browser else 'deny'
            if request.decide(action) and action=='open':
                if not QDesktopServices.openUrl(QUrl(request.url)):
                    self.controller.notify('Navegador','El sistema no pudo abrir el enlace.','warning')
            box.deleteLater()
        box.finished.connect(finished)
        box.open()

    def review_discovered_video(self):
        from live_panel import open_panel
        open_panel(self)
        self.live_panel.tabs.setCurrentWidget(self.live_panel.history)

    def handle_event(self,event):
        kind,data=event['kind'],event['data']
        if kind=='monitor_result':
            self.monitor.accept(data)
            return
        if kind in ('live_frame','live_result'):
            if hasattr(self,'live_panel'):self.live_panel.receive(kind,data)
            return
        if kind=='snapshot':
            from live_panel import suggest
            self.monitor.follow(data)
            suggest(self,data)
            if self._report_model is not None and self._report_model['snapshot'].get('account_ref')!=self.controller.report_view().get('account_ref'):
                self.clear_report_preview()
            required=data.get('required_pending_reviews') or []
            for key,value in list(self._review_overrides.items()):
                if (key in required)==value:self._review_overrides.pop(key,None)
            self._snapshot_pending=data;self.react_snapshot(data)
        elif kind=='log':self._logs_dirty=True
        elif kind=='update_checked':
            detail=f"AKIRA {data['version']} disponible" if data.get('available') else data.get('detail','')
            self.settings_panel.update_status.setText(detail)
            self.settings_panel.download_update_button.setEnabled(bool(data.get('available')))
            self.settings_panel.install_update_button.setEnabled(bool(data.get('available') and self.controller.update_artifact))
            if data.get('available'):
                self.settings_panel.update_status.setToolTip(data.get('notes',''))
                if data.get('explicit'):
                    self.dialog_text('ACTUALIZACIÓN DISPONIBLE',detail+'\n\n'+data.get('notes',''))
        elif kind=='update_progress':
            self.settings_panel.update_status.setText('Descargando instalador · '+number(100*data['done']/data['size'],0)+'%')
        elif kind=='update_downloaded':
            self.settings_panel.update_status.setText(f"AKIRA {data['version']} listo para actualizar y reiniciar.")
            self.settings_panel.install_update_button.setEnabled(True)
            self.confirm_update_install()
        elif kind=='update_exit':
            self._maintenance_exit=True
            self.close()
        elif kind=='privacy_reset':
            if data:
                if self.enroll_privacy_pin(windows_verified=True):self.information('Privacidad','PIN restablecido.')
            else:self.show_error('Windows no confirmó la identidad. Se conserva el PIN actual.')
        elif kind=='mobile_started':
            self.mobile_status.setText('Activo en red local · '+data)
            self.refresh_mobile_devices()
        elif kind=='mobile_pair':
            self.approve_mobile(data)
        elif kind=='mobile_action':
            self.confirm_mobile_action(data)
        elif kind=='chat_progress':
            if data.get('stage')=='RESPONDIENDO':
                self._stream_text=str(data.get('detail',''))
                if self.page_index==5:self.render_chat()
            else:self.chat_progress.setText(human(data.get('stage',''))+' · '+human(data.get('detail','')))
            self.sync_chat_activity()
        elif kind=='chat_reply':
            self.director.busy(False);self._stream_text=''
            from akira_live2d import expression_for_reply
            self.director.publish('alert' if data.get('error') else expression_for_reply(data['text']),'respuesta',force=True);self.chat_progress.setText('');self.render_chat();self.chat_send.setEnabled(True)
            self.chat_retry.setVisible(bool(data.get('error')))
            self.chat_continue.setVisible(bool(data.get('truncated')) and not data.get('error'))
            self._avatar_reaction_until=time.monotonic()+6
            self.chat_reaction_timer.start(6000)
        elif kind=='settings_saved':
            self.cfg=self.controller.cfg;self.settings_panel.saved(data);self.settings_panel.save_button.setEnabled(True)
            self.settings_panel.message.setText('Cuenta guardada en Solo análisis. Al conectar, pulsa Activar operativa para autorizar esa cuenta.' if data['result'].get('account_confirmation_required') else 'Guardado. Los nuevos ajustes se usarán al reconectar MT5.' if data['result'].get('connection_pending') else 'Guardado y aplicado · revisión '+str((data['result'].get('configuration') or {}).get('revision','—'))+'.' if data['result'].get('settings_applied') else 'Guardado; esperando confirmación del motor.')
            paths=data.get('paths') or []
            if 'desktop.start_with_windows' in paths and not self.controller.preview:
                from windows_identity import configure_windows_startup
                try:configure_windows_startup(self.cfg['desktop']['start_with_windows'],self.controller.folder)
                except (OSError,RuntimeError) as error:self.show_error(str(error))
            if any(p.startswith('desktop.') or (p.startswith('studio.') and p!='studio.language_voice_in') for p in paths):
                self.apply_visual(self.cfg['studio'])
            if any(p.startswith('voice.') or p=='studio.language_voice_in' for p in paths):
                if getattr(self,'call_dialog',None) and self.call_dialog.isVisible():
                    self.voice_state.setText('Preferencias de voz guardadas.')
            if any(p=='studio.avatar' or p.startswith('studio.avatar.') for p in paths):self.set_avatar(self.cfg['studio']['avatar'])
            self.render_budget(self.controller.view)
        elif kind=='mt5_account_detected':
            self.settings_panel.use_mt5_button.setEnabled(True);self.settings_panel.message.setText(data['detail'])
        elif kind=='wallpaper_imported':self.settings_panel.media_imported(data)
        elif kind=='font_imported':self.settings_panel.font_imported(data)
        elif kind=='sprites_imported':
            dialog=getattr(self,'_sprite_dialog',None)
            if dialog and dialog.isVisible():dialog.populate(data);dialog.status.setText(str(len(data))+' fotogramas importados; los estados ambiguos se pueden corregir.')
        elif kind=='network':self.director.network(data['online'] is not False)
        elif kind=='resources':
            from resource_optimizer import effective_desktop
            policy=effective_desktop(self.cfg.get('desktop'))
            if policy.get('performance_profile')!=getattr(self,'_visual_studio_profile',None):
                self.apply_visual(self.cfg['studio'],policy)
                self.controller.assistant._managed_model.reconfigure(policy)
            self.settings_panel.refresh_resources_preview(policy)
            runtime=self.controller.assistant._managed_model.effective_parameters()
            detail=' · '.join(name+': '+number(value['ram_mb'],0)+' MB' for name,value in data.get('processes',{}).items())
            if runtime.get('owned_pid'):
                detail+='\nIA en uso: '+str(runtime['context_tokens'])+' tokens · '+str(runtime['cpu_threads'])+' hilos CPU.'
                if runtime.get('gpu_device'):
                    device=runtime['gpu_device']
                    available=runtime.get('gpu_available_mib_at_start')
                    if available is not None:device+=f' · {available} MiB libres al iniciar'
                    detail+='\n'+device
                if runtime.get('gpu_status'):detail+='\n'+runtime['gpu_status']
            if runtime.get('recovery_detail'):detail+='\n'+runtime['recovery_detail']
            self.resource_line.setText(detail+'\n'+str(policy.get('resource_reason') or ''))
        elif kind=='command_result':
            cmd=data.get('command') or {}
            if cmd.get('action') == 'observe_symbol':
                if cmd.get('symbol') == self.observe_name.text().strip():
                    self.verified_fx = cmd['symbol'] if data.get('eligible_fx') else None
                    self.observe_result.setText(str(data.get('detail') or data.get('error') or 'Sin datos'))
                return
            if cmd.get('action')=='verify_pending' and 'require' in cmd and not data.get('ok'):self._review_overrides.pop(cmd.get('id'),None);self.pending_selected()
            details='\n'.join(str(r.get('symbol',''))+': '+str(r.get('detail','')) for r in data.get('results') or [])
            self.controller.notify('Resultado de solicitud',str(data.get('detail') or data.get('error') or data.get('note') or details or ('Solicitud procesada' if data.get('ok') else data)), 'info' if data.get('ok') else 'warning')
        elif kind=='media_permission':self.media_permission(data)
        elif kind=='notice':
            self.render_notices();prefs=self.cfg['desktop']
            if prefs.get('notifications',True):
                if prefs.get('notification_sound',True):QApplication.beep()
                if prefs.get('notification_popup',True):self.show_toast(data)
        elif kind=='error':self.settings_panel.save_button.setEnabled(True);self.settings_panel.risk_save_button.setEnabled(True);self.settings_panel.use_mt5_button.setEnabled(True);self.show_error(data)
        elif kind=='exported':self.information('Archivo guardado',data['path'])
        elif kind=='report_preview':
            try:current=self.report_request()
            except ValueError:current=None
            if data['request']==current and data['model']['snapshot'].get('account_ref')==self.controller.report_view().get('account_ref'):
                self._report_key=current;self._report_model=data['model']
                set_document(self.report_preview,data['text'])
        elif kind=='translation':
            if data['locale']==self.tr.locale:
                self.tr.change(self.tr.locale,self.tr.pack);self.retranslate();self.settings_panel.message.setText(('Traducción aplazada durante el chat. ' if data.get('paused') else '')+str(data['completed'])+'/'+str(data['total']))
        elif kind=='voices':self.populate_voices(data)
        elif kind=='voice':self.voice_event(data)
        elif kind=='ai_provider_checked':self.information('Proveedor IA',str(data.get('answer') or data.get('error') or data))
        elif kind=='source_check':self.information('Fuentes',self.source_result(data))
        elif kind=='keys_saved':self.settings_panel.message.setText('Las claves se guardaron y reemplazan a las anteriores.');self.information('API guardadas','Las claves se guardaron en este equipo. Pulsa Comprobar fuentes para revisar el acceso.')
        elif kind=='voice_download':self.voice_download_event(data)
        elif kind=='repair_progress':self.chat_progress.setText(human(data));self.settings_panel.message.setText(human(data))
        elif kind=='ai_repair':
            self.chat_progress.setText('');self.settings_panel.message.setText('IA reparada y comprobada.' if data.get('ready') else human(data.get('detail')))
            if data.get('ready'):
                self.director.publish('happy','IA reparada',force=True);self._avatar_reaction_until=time.monotonic()+6;dialog,box=self.dialog_text('¡La IA se ha reparado!','Akira generó una respuesta real y ya está lista para conversar.',620)
                sticker=AvatarWidget(self.director,self.asset_root,self.cfg['studio'].get('reduce_motion',False),dialog)
                sticker.setFixedSize(110,110)
                dialog.layout().insertWidget(1,sticker)
                self.integrate_avatar(sticker)
            else:self.information('Reparación pendiente',human(data.get('detail') or data.get('error') or 'No se confirmó la reparación. Revisa la conexión y vuelve a intentarlo.'))
        elif kind=='knowledge' and data.get('stage')!='ACTUALIZANDO':
            self.controller.notify('Biblioteca de conversación',str(data.get('detail') or data.get('stage') or 'Estado actualizado'))
        elif kind=='attachment':
            self._attachment_text=data['text'];self.chat_progress.setText('Adjunto preparado. Escribe qué quieres consultar sobre él.');self.navigate(5)
        elif kind=='cache_preview':
            if self.confirm('Limpiar caché',str(round(data['bytes']/1048576,2))+' MB recuperables. '+data['scope']):
                from cache_maintenance import clean
                self.controller.job('cache_clean',lambda:clean(self.controller.folder,data),'source_check')

    def react_snapshot(self,view):
        if self.controller.chat_busy or self.director.playing or not self.director.online or time.monotonic()<max(getattr(self,'_avatar_reaction_until',0),self.director._wake_until):return
        if self.chat_entry.hasFocus() and self.chat_entry.text():return
        tickets={str(row['ticket']) for row in [*(view.get('orders') or []),*(view.get('positions') or [])] if row.get('owned') and row.get('ticket')}
        before=getattr(self,'_avatar_tickets',None);self._avatar_tickets=tickets
        if before is not None and tickets-before:self.director.publish('happy','ticket confirmado');self._avatar_reaction_until=time.monotonic()+3;return
        evaluating=bool(view.get('connected')) and any(row.get('checked_at') for row in (view.get('symbols') or {}).values())
        self.director.publish('waiting' if view.get('paused') else 'analyzing' if evaluating or any(view.get('candidates',{}).values()) else 'idle','motor')

    def render(self,view):
        self.view=view;a=view.get('account') or {};currency=a.get('currency','USD');mode=view.get('mode',self.cfg['mode']);gate=view.get('execution_gate') or {}
        connected=bool(view.get('connected'));self.connection.setText(('● '+self.text('CONECTADO')) if connected else '● '+self.text('ESPERANDO MT5'))
        self.system_connectivity.setText('● MT5 conectado' if connected else '● MT5 no conectado')
        color='color:'+(INK['green'] if connected else INK['amber'])+';'
        if self.system_connectivity.styleSheet()!=color:self.system_connectivity.setStyleSheet(color)
        ai_ready=bool(self._model_status.get('ready'))
        phase=self._model_status.get('phase')
        state={'IDLE':'IA en reposo','MISSING':'Falta instalar IA','FAILED':'IA sin respuesta · Reparar','ERROR':'Error de IA · Reparar','DISABLED':'Vista previa'}.get(phase,'Comprobando IA…')
        self.resource_connectivity.setText('● IA disponible' if ai_ready else '● '+state)
        self.resource_connectivity.setToolTip(str(self._model_status.get('detail','')))
        color='color:'+(INK['green'] if ai_ready else INK['amber'])+';'
        if self.resource_connectivity.styleSheet()!=color:self.resource_connectivity.setStyleSheet(color)
        if self.sensitive_field and self._revealed_identity!=(a.get('login'),a.get('server')):
            self.hide_sensitive(redraw=False)
        if connected!=getattr(self,'_connection_ready',None):
            self._connection_ready=connected;self.connection.setStyleSheet('color:'+ (INK['green'] if connected else INK['amber'])+';')
            self.connection_footer.setStyleSheet('color:'+(INK['green'] if connected else INK['amber'])+';')
        self.connection_footer.setText('● MT5 '+('conectado' if connected else 'esperando'))
        self.mode_button.setEnabled(connected and not self.controller.preview)
        connection=view.get('mt5_connection') or {};message=str(connection.get('message') or view.get('error') or 'Esperando conexión con MetaTrader 5.')
        action=str(connection.get('next_action') or 'Abre MT5 con tu cuenta demo conectada. Si hay varios terminales, deja abierto el deseado y pulsa Volver a detectar.')
        delay=connection.get('retry_seconds') or 0
        detail=message+' '+action+(f' Próximo intento en {delay} segundos.' if delay else '')
        self.mt5_banner.setVisible(not connected);self.mt5_detail.setText(detail)
        self.mt5_retry.setEnabled(not self.controller.preview and connection.get('code') not in ('CONNECTING','INSPECTING'))
        self.settings_panel.mt5_status.setText('MT5 conectado · cuenta '+str(connection.get('account_type') or 'comprobada')+'.' if connected else detail)
        if self.page_index in (1,6):
            from studio_guidance import operation_status
            self.settings_panel.execution_status.setText(operation_status(view,self.controller.cfg,self.private))
            self.entry_state.setText(self.settings_panel.execution_status.text())
        account_label={'login':str(a.get('login') or 'Sin cuenta'),
                       'server':str(a.get('server') or 'Sin servidor'),
                       'amounts':'Libre '+number(a.get('margin_free'))+' '+currency}
        if self._privacy_unlocked:
            self.account_badge.setText('Cuenta '+account_label['login']+' · '+account_label['server'])
            self.account_badge.setToolTip('Desbloqueado: pulsa para bloquear manualmente')
        else:
            self.account_badge.setText('Cuenta privada')
            self.account_badge.setToolTip('Desbloquea toda la información con tu PIN')
        for key,metric in self.metrics.items():
            value=a.get(key) if key in a else view.get(key)
            metric.value.setText(('••••••' if self.private else number(value)+' '+currency) if key!='cycle_ms' else number(value,0)+' ms')
        timing=view.get('cycle_breakdown_ms') or {}
        if timing:
            self.metrics['cycle_ms'].setToolTip('\n'.join(
                f'{name} · {number(timing.get(key),1)} ms' for key,name in (
                    ('analysis_execution','Análisis y MT5'),('snapshot_ui','Preparar datos para pantalla'),
                    ('postprocessing','Trabajo posterior'))))
        self.render_budget(view)
        self.mode_label.setText(('VISTA PREVIA · ' if self.controller.preview else '')+('Sin conexión con MT5: no se pueden enviar órdenes.' if not connected and not self.controller.preview else str(gate.get('reason')) if gate.get('reason') else self.text('SOLO ANÁLISIS · NO ENVÍA ÓRDENES') if mode!='trade' else self.text('OPERATIVA AUTORIZADA')))
        self.mode_button.setText(self.text('INICIAR OPERATIVA') if mode!='trade' or view.get('paused') else self.text('PAUSAR NUEVAS ENTRADAS'))
        self.clock_label.setText(self.controller.cfg['locale']['timezone']+'\n'+when(view.get('as_of_utc') or view.get('updated'),self.controller.cfg))
        from conversation_core import presentation
        summary=['● '+presentation(self.controller.assistant.conversation.snapshot(),self._model_status,self.controller.chat_busy)['label']]
        health=self.controller.assistant.ai_health.snapshot()
        if self._model_status.get('verified_reply_at'):
            summary.append('Última prueba con texto · '+when(self._model_status['verified_reply_at'],self.controller.cfg))
        if health.get('provider'):
            summary.append('IA: '+str(health.get('provider'))+' · '+str(health.get('model'))+' · '+str(health.get('phase'))+' · primer texto '+str(health.get('first_token_seconds') or '—')+' s')
            if health.get('last_error'):summary.append('Último error IA: '+health['last_error'])
        summary.append('● MT5 conectado' if connected else '◷ Esperando conexión con MT5')
        from studio_guidance import activity
        summary.extend(symbol+' · '+(activity(view,symbol) or human(state.get('state') or 'Esperando datos')) for symbol,state in (view.get('status') or {}).items())
        # Full exact AI order states remain in the order/evidence workspace.
        # Do not put QUEUED/CHANGED_EVIDENCE or provider internals in the
        # small system-state card, where they look like unexplained errors.
        ai_details=[symbol+' · '+human(row.get('reason') or row.get('state') or 'Revisión en curso')
                    for symbol,row in (view.get('ai_execution_review') or {}).items()]
        learning=view.get('learning_status') or {}
        full_detail='\n\n'.join(summary+ai_details+(['Aprendizaje: '+str(learning.get('detail',''))] if learning else []))
        if learning:summary.append('Aprendizaje: '+str(learning.get('confirmed_closures',0))+' cierres · '+str(learning.get('validated_models',0))+' modelos validados.')
        self.system_text.setText('\n'.join(summary));self.system_text.setToolTip(full_detail)
        for symbol,(price,status,chart) in (self.home_markets.items() if self.page_index==0 else []):
            info=(view.get('symbols') or {}).get(symbol) or {};price.setText(number(info.get('bid')));status.setText(market_activity(view,symbol)['text'])
            from studio_guidance import bands
            stale=not connected or (info.get('freshness') or {}).get('M15',{}).get('ready') is False
            chart.plot.liquidity=bands(info.get('liquidity_heatmap') or {},'current_intensity',stale)
            chart.setToolTip('Liquidez estimada · MT5' if chart.plot.liquidity and (info.get('liquidity_heatmap') or {}).get('status')=='ESTIMATED' else 'Liquidez modelada por proveedor' if chart.plot.liquidity else 'Sin mapa vigente')
            chart.set_data((info.get('bars_by_timeframe') or {}).get('M15') or info.get('bars') or [])
        if self.page_index==1:self.render_pending()
        elif self.page_index==2:self.render_account()
        elif self.page_index==3:self.render_analysis()
        elif self.page_index==4:self.render_sources(visible_only=True)
        elif self.page_index==7:self.render_terminal()
        if self.page_index==0:self.render_notices()

    def render_budget(self,view=None):
        view=view if view is not None else self.controller.view
        data=risk_dashboard(view,self.cfg,self.private)
        self.metrics['reserved_risk'].value.setText(data['metric_value'])
        self.metrics['reserved_risk'].caption.setText(data['metric_caption'])
        self.metrics['reserved_risk'].setToolTip('Límite efectivo de pérdida por orden. Debajo aparecen el riesgo ya reservado y el presupuesto conjunto. Ajustar abre los controles guardables de esta cuenta.')
        self.budget_config.setText(data['configured']);self.budget_text.setText(data['usage']);self.budget_status.setText(data['state'])
        self.budget_limit_bar.setValue(data['budget_pct']);self.budget_bar.setValue(data['used_pct'])
        self.budget_limit_bar.setEnabled(data['ready']);self.budget_bar.setEnabled(data['ready'])
        self.budget_limit_bar.setFormat(data['budget_format']);self.budget_bar.setFormat(data['usage_format'])
        empty=bool(view.get('connected')) and not view.get('orders') and not view.get('positions')
        blocked=bool(view.get('connected')) and any('BLOQUE' in str(r.get('state','')).upper() for r in (view.get('status') or {}).values())
        self.budget_activity.setVisible(empty or blocked);self.budget_reasons.setVisible(empty or blocked)
        self.budget_reasons.setToolTip('')
        if blocked:
            from studio_presenter import entry_explanation
            reason=entry_explanation(view,self.private)
            self.budget_activity.setText(reason)
            self.budget_reasons.setToolTip(reason)
        elif empty:
            rows=[market_activity(view,symbol) for symbol,on in self.cfg['symbols'].items() if on]
            self.budget_activity.setText('Próximas entradas\n'+'\n'.join(row['title']+': '+row['state']+(' · '+row['detail'][:220] if not self.private else '') for row in rows))
        if hasattr(self,'settings_panel'):self.settings_panel.refresh_risk_preview()

    def pending_rows(self):
        from pending_verification import targets,identity
        view=self.controller.view or getattr(self,'view',{});plans=targets(view)
        actual={(str(o.get('ticket')),o.get('symbol')) for o in view.get('orders') or []}
        rows=[]
        for plan in plans:
            state='CONFIRMADA MT5' if (str(plan.get('ticket')),plan.get('symbol')) in actual else 'RECONCILIAR CON MT5' if plan.get('ticket') else 'PROPUESTA'
            check=(view.get('pending_verifications') or {}).get(identity(plan)) or {}
            status=check.get('state') or state
            row={**plan,'display_state':state,'verification':check,'status_label':status}
            rows.append((identity(plan),row))
        return rows
    def render_pending(self,*args):
        if not hasattr(self,'pending_table'):return
        view=self.controller.view or getattr(self,'view',{});rows=self.pending_rows();query=self.pending_search.text().casefold();symbol=self.pending_symbol.currentText();display=[]
        for key,row in rows:
            if symbol!='ALL' and row.get('symbol')!=symbol:continue
            if query and query not in json.dumps(row,ensure_ascii=False).casefold():continue
            side='BUY' if row.get('side')==1 else 'SELL';risk=abs(float(row.get('entry',0))-float(row.get('sl',0)));rr=abs(float(row.get('tp',0))-float(row.get('entry',0)))/risk if risk else 0
            display.append((key,[row.get('symbol'),side+' '+str(row.get('kind','')),number(row.get('entry')),number(row.get('sl')),number(row.get('tp')),number(rr),row['display_state'],str(row.get('reason',''))[:160]],row))
        self.pending_table.update_rows(display)
        self.pending_metrics['candidates'].value.setText(str(sum(len(r) for r in (view.get('candidates') or {}).values())))
        active=sum(1 for job in (view.get('pending_verification_requests') or {}).values() if not job.get('terminal',False))
        self.pending_metrics['confirmed'].value.setText(str(len(view.get('orders') or [])));self.pending_metrics['review'].value.setText(str(active));self.pending_metrics['rejected'].value.setText(str(sum(1 for rows in (view.get('audit') or {}).values() for row in rows if row.get('status')=='PENDING_REJECTED')))
        if self.pending_table.currentRow()<0 and display:self.pending_table.selectRow(0)
        self.pending_selected()
        self.render_operation_details(view,rows)
    def selected_plan(self):return self.pending_table.rows.get(self.pending_table.selected_key())
    def pending_selected(self):
        plan=self.selected_plan()
        if not plan:return
        self.pending_title.setText(str(plan['symbol'])+' · '+('BUY' if plan['side']==1 else 'SELL')+' '+str(plan['kind']))
        for key,widget in self.pending_levels.items():widget.setText(number(plan.get(key)))
        check=plan.get('verification') or {};set_document(self.pending_evidence,rich_text('\n\n'.join(str(s['name'])+' · '+str(s['state'])+'\n'+str(s['detail']) for s in check.get('stages') or [])+'\n\nTesis técnica completa:\n'+str(plan.get('reason',''))))
        info=(self.controller.view.get('symbols') or {}).get(plan['symbol']) or {};frames=info.get('frames') or {};set_document(self.pending_timeframes,frame_html(frames));set_document(self.pending_text,plan_summary(plan,frames))
        self.pending_chart.set_data((info.get('bars_by_timeframe') or {}).get('M15') or info.get('bars') or [],{'Entrada':plan.get('entry'),'SL':plan.get('sl'),'TP':plan.get('tp')})
        from execution_review import request_id
        review=(self.controller.view.get('research',{}).get('pending_reviews') or {}).get(request_id(plan)) or {}
        state=str(review.get('state') or 'PENDIENTE DE DICTAMEN EXACTO')
        detail=str(review.get('error') or (review.get('data') or {}).get('reason') or 'El envío requiere niveles y volumen exactos aprobados por IA.')
        self.pending_state.setText(plan['display_state']+'\nRevisión IA obligatoria: '+state+' · '+detail+'\n'+str(check.get('detail') or 'El envío vuelve a verificar permisos, precio, margen y riesgo.'))
        self.pending_state.setToolTip('Esenciales pendientes: '+', '.join(check.get('critical_missing') or [])+'\nIA: '+str(check.get('ai_gate') or 'opcional'))
        self.pending_timeline.setText('Tesis '+str(plan.get('key') or '')+'\n'+('Ticket MT5 '+str(plan['ticket']) if plan.get('ticket') else 'Sin ticket confirmado; es una propuesta.')+'\n'+str(plan.get('status_label','')))

    def analysis_pending_selected(self):
        if not hasattr(self,'analysis_pending_table'):return
        plan=self.analysis_pending_table.rows.get(self.analysis_pending_table.selected_key())
        if not plan:
            self.analysis_pending_detail.setText('Selecciona una propuesta para consultar su estado y motivos.')
            return
        self.analysis_pending_detail.setText(
            str(plan.get('status_label') or plan.get('display_state') or 'PROPUESTA')+
            ' · '+str(plan.get('reason') or 'Sin tesis registrada')[:450])
    def verify_analysis_selected(self):
        key=self.analysis_pending_table.selected_key()
        plan=self.analysis_pending_table.rows.get(key)
        if plan:
            self.controller.request({'action':'verify_pending','symbol':plan['symbol'],'id':key,'deep':True})
    def send_analysis_selected(self):
        key=self.analysis_pending_table.selected_key()
        plan=self.analysis_pending_table.rows.get(key)
        if not plan:return
        if plan.get('ticket'):
            self.information('Pendiente','Ya tiene ticket MT5. No debe enviarse de nuevo.')
            return
        detail=('Se comprobarán permisos, revisión IA exacta, riesgo, margen y geometría antes del envío.\n'
                +str(plan['symbol'])+' · '+str(plan['entry']))
        if self.confirm('Enviar propuesta',detail):
            self.controller.request({'action':'assistant_plan','candidate_id':key,
                                     'symbol':plan['symbol'],'side':'BUY' if plan['side']==1 else 'SELL',
                                     'kind':plan['kind'],'entry':plan['entry'],'sl':plan['sl'],
                                     'tp':plan['tp'],'reason':plan.get('reason') or 'Propuesta seleccionada'})
    def cancel_analysis_selected(self):
        plan=self.analysis_pending_table.rows.get(self.analysis_pending_table.selected_key())
        if not plan:return
        if not plan.get('ticket'):
            self.information('Pendiente','La propuesta no es una orden confirmada en MT5.')
            return
        if self.confirm('Retirar pendiente','¿Retirar el ticket '+str(plan['ticket'])+'? Se comprobará que pertenece a AKIRA.'):
            self.controller.request({'action':'cancel_pending','ticket':plan['ticket']})
    def render_account(self):
        v=self.controller.view
        for name in ('orders','positions'):
            rows=[]
            for order in v.get(name) or []:
                side=order.get('side');kind=order.get('kind') or '';side='BUY' if side in (1,'BUY') else 'SELL' if side in (-1,'SELL') else str(order.get('type',''))
                values=[order.get('ticket'),order.get('symbol'),side+' '+kind,number(order.get('volume'),2),number(order.get('entry',order.get('price_open',order.get('price')))),number(order.get('sl')),number(order.get('tp'))]
                if name=='positions':values.append('••••••' if self.private else number(order.get('profit',order.get('pnl'))))
                values.append('AKIRA' if order.get('owned') else 'Usuario / externa');rows.append((str(order.get('ticket')),values,order))
            getattr(self,name).update_rows(rows)
        self.render_budget(v)
        from security_details import security_text
        try:set_document(self.security,rich_text('Importes ocultos por privacidad. La autorización, SL, margen, riesgo y reconciliación siguen activos. Pulsa el control de la cuenta para mostrar el detalle.' if self.private else security_text(v,self.cfg)))
        except TypeError:set_document(self.security,rich_text((v.get('execution_gate') or {}).get('reason') or 'Cada envío comprueba cuenta autorizada, margen y límite de pérdida.'))
        rows=[]
        for symbol,entries in (v.get('audit') or {}).items():
            for index,row in enumerate(entries[-80:]):rows.append((symbol+str(index),[when(v.get('updated'),self.controller.cfg),symbol,row.get('status'),row.get('reason')],row))
        self.audit_table.update_rows(rows)

    def render_analysis(self):
        if not hasattr(self,'analysis_widgets'):return
        from chart_indicators import indicator_description,order_levels,price_overlays
        v=self.controller.view;tf=self.timeframe.currentText()
        strategy=v.get('strategy_applied') or {}
        self.applied_strategy.setText('Estrategia aplicada · '+str(strategy.get('name') or 'Esperando al motor')+
            (' · v'+str(strategy['version'])+' · '+(when(strategy.get('applied_at'),self.cfg) if strategy.get('applied_at') else 'cargada al iniciar') if strategy.get('version') else ''))
        orders=list(v.get('orders') or ())
        positions=list(v.get('positions') or ())
        identity=v.get('account') or {};connection=v.get('mt5_connection') or {}
        account_type=str(connection.get('account_type') or identity.get('type') or 'sin identificar')
        self.analysis_connection_status.setText(('MT5 conectado' if v.get('connected') else 'MT5 desconectado')+
            ' · '+account_type+' · '+('Nuevas entradas pausadas' if v.get('paused') else 'Solo análisis' if v.get('mode')!='trade' else 'Operativa autorizada')+
            ' · '+str(len(orders))+' pendientes, '+str(len(positions))+' posiciones')
        budget=risk_dashboard(v,self.cfg,self.private)
        self.analysis_risk_status.setText(budget['state']+'\n'+budget['configured']+'\n'+budget['usage'])
        self.render_market_indicators(v,tf,[*orders,*positions],indicator_description,order_levels,price_overlays)

    def render_operation_details(self,view,pending_rows):
        orders=view.get('orders') or ()
        positions=view.get('positions') or ()
        self.analysis_pending_table.update_rows([
            (str(key),[row.get('symbol'),('BUY' if row.get('side') in (1,'BUY') else 'SELL')+' '+str(row.get('kind') or ''),
             number(row.get('entry')),number(row.get('sl')),number(row.get('tp')),str(row.get('status_label') or row.get('display_state') or 'PROPUESTA')],row)
            for key,row in pending_rows][:120])
        self.analysis_pending_selected()
        self.analysis_positions_table.update_rows([
            (str(row.get('ticket')),[row.get('ticket'),row.get('symbol'),
             'BUY' if row.get('side') in (1,'BUY') else 'SELL',number(row.get('volume'),2),
             number(row.get('sl')),number(row.get('tp')),
             '••••••' if self.private else number(row.get('profit',row.get('pnl')))],row)
            for row in positions][:120])
        rows=[]
        for state,collection in (('Pendiente confirmada',orders),('Posición abierta',positions)):
            for row in collection:
                rows.append((str(row.get('ticket'))+state,[row.get('symbol'),state,number(row.get('entry')),number(row.get('sl')),number(row.get('tp'))],{}))
        self.analysis_orders.update_rows(rows)

    def render_market_indicators(self,v,tf,orders,indicator_description,order_levels,price_overlays):
        for symbol,widget in self.asset_activity_labels.items():widget.setText(market_activity(v,symbol)['text'])
        for symbol,(price,table,chart,legend) in self.analysis_widgets.items():
            info=(v.get('symbols') or {}).get(symbol) or {};frames=info.get('frames') or {};values=frames.get(tf) or {};price.setText(number(info.get('bid')))
            keys=['ema9','ema21','ema50','ema200','rsi','macd','adx','atr','stochastic','williams','cci','mfi','roc','obv_slope','volume_ratio','vwap','bos','sweep','fib382','fib50','fib618','range_hi','range_lo','sma20','wma20','hma20','ichimoku_tenkan','ichimoku_kijun','ichimoku_span_a_current','ichimoku_span_b_current','parabolic_sar','supertrend','supertrend_direction','zigzag_last_confirmed','donchian_high20','donchian_low20','keltner_upper','keltner_lower','chandelier_buy_stop','chandelier_sell_stop','cmf20','accumulation_distribution','demarker14','pivot_pp_previous','fvg_last_three','volume_profile_poc_estimated'];rows=[]
            # Data-driven table: show every available indicator in the
            # engine's actual timeframe snapshot, not a three-row viewport.
            extra=values.get('extra') or {}
            if not isinstance(extra,dict):extra={}
            observed={**extra,**values}
            available=[k for k,value in observed.items()
                       if isinstance(value,(int,float)) and not isinstance(value,bool)
                       and value is not None and k not in ('timestamp','time','last_bar','quote_time')]
            ordered=list(dict.fromkeys([*keys,*sorted(available)]))
            for key in ordered:
                value=observed.get(key)
                if value is None:continue
                if not isinstance(value,(int,float)):continue
                rows.append((key,[INDICATORS.get(key,key.replace('_',' ').upper()),number(value),indicator_description(key) or tf],{}))
            self.analysis_widgets[symbol][3].setToolTip(str(len(rows))+' indicadores numéricos disponibles del motor en '+tf)
            table.update_rows(rows)
            bars=(info.get('bars_by_timeframe') or {}).get(tf) or []
            last=bars[-1]['time'] if bars else None
            freshness=(info.get('freshness') or {}).get(tf,{})
            stale=freshness.get('ready') is False or not v.get('connected')
            cache_key=(tf,last,len(bars),tuple(values.get(key) for key in ('ema9','ema21','ema50','ema200')))
            cached=getattr(chart,'_closed_overlays',None)
            if bars and not stale:
                if cached is None or cached[0]!=cache_key:
                    cached=(cache_key,price_overlays(bars,values))
                    chart._closed_overlays=cached
                overlays=cached[1]
            else:overlays={}
            forming=(info.get('forming_by_timeframe') or {}).get(tf)
            if forming and not stale:
                bars=[*bars,forming]
                overlays={name:[*series,None] for name,series in overlays.items()}
            levels=order_levels(info,orders,symbol)
            report = info.get('movement_m5') or {}
            if report and not stale and v.get('connected') and tf == 'M5':
                levels.update({'Ruptura superior M5': report['high'], 'Ruptura inferior M5': report['low']})
            from studio_guidance import bands
            heat=info.get('liquidity_heatmap') or {}
            key='historical_intensity' if self.heatmap_scope.currentText()=='Histórico' else 'current_intensity'
            chart.plot.liquidity=bands(heat,key,stale)
            chart.plot_frame=tf
            chart.plot.display_zone=self.cfg["locale"]["timezone"]
            chart.set_data(bars,levels,overlays,{'rsi14':values.get('rsi'),'macd':values.get('macd'),'atr14':values.get('atr')})
            series_guide=[f'{name}: {indicator_description(name.lower().replace(" ",""))}' for name in overlays]
            chart.setToolTip('\n'.join(series_guide+[f'{name}  {number(value)}' for name,value in levels.items()]))
            legend.setText((f'MT5 · {tf} · última vela cerrada {when(last,self.cfg)}' if last else f'{tf} · sin velas disponibles')+
                (f' · {self.cfg["locale"]["timezone"]}' if last else '')+
                ((' · Liquidez '+('modelada' if heat['status']=='PROVIDER_MODELLED' else 'estimada MT5')+' · azul baja / turquesa media / ámbar alta') if chart.plot.liquidity else '')+
                (' · datos vencidos' if last and stale else '')+
                (' · vela en formación' if forming and not stale else '')+
                (' · '+', '.join(overlays) if overlays else '')+
                ('\n'+report['text'] if report and not stale and v.get('connected') else '')+
                ('\nMT5 línea continua · solicitud discontinua · propuesta punteada' if levels else ''))
        bands=[]
        scope='historical_intensity' if self.heatmap_scope.currentText()=='Histórico' else 'current_intensity'
        for symbol in ('BTCUSDm','XAUUSDm'):
            instrument=(v.get('symbols') or {}).get(symbol) or {}
            if not v.get('connected') or (instrument.get('freshness') or {}).get(tf,{}).get('ready') is False:continue
            source=instrument.get('liquidity_heatmap') or {}
            if source.get('status') not in ('ESTIMATED','PROVIDER_MODELLED'):continue
            for level in sorted(source.get('bands') or [],key=lambda x:x.get(scope,0),reverse=True)[:8]:
                intensity=max(0,min(100,float(level.get(scope,0))))
                bar='▰'*max(0,min(10,round(intensity/10)))
                key=symbol+':'+str(level.get('low'))+':'+scope
                origin='Proveedor · NIVELES MODELADOS' if source['status']=='PROVIDER_MODELLED' else 'MT5 · ACTIVIDAD ESTIMADA'
                if source.get('updated'):origin+=' · '+when(source['updated'],self.cfg)
                bands.append((key,[symbol,f"{level['low']:,.2f}–{level['high']:,.2f}",bar+f" {intensity:.0f}%",origin],level))
        self.heatmap_table.update_rows(bands)
        btc=((v.get('symbols') or {}).get('BTCUSDm') or {})
        real=btc.get('liquidations_reported') or {}
        if real.get('status')=='PROVIDER_REPORTED_AGGREGATED_EXECUTIONS':
            reported=f"CoinGlass · ejecuciones agregadas por periodo: LONG {real['long_liquidations_usd']:,.0f} USD; SHORT {real['short_liquidations_usd']:,.0f} USD. No tienen niveles de precio individuales."
        else:
            reported='Liquidaciones ejecutadas: sin datos agregados actuales confirmados.'
        self.heatmap_note.setText('La procedencia y el instrumento se muestran por banda. La actividad estimada por ticks se distingue de ejecuciones confirmadas. '+reported)
        from market_preparation import preopen_text
        sections=[]
        for symbol,state in (v.get('status') or {}).items():
            plan=((v.get('symbols') or {}).get(symbol) or {}).get('preopen_plan')
            regime=(((v.get('symbols') or {}).get(symbol) or {}).get('adaptive_regime') or {})
            candidates=', '.join(str(item).replace('_',' ').lower() for item in (regime.get('candidates') or []))
            readable=(str(state.get('detail') or 'Esperando lectura del mercado.')
                      .replace('RUNNER_CONTINUATION','Continuación con runner')
                      .replace('runner_continuation','continuación con gestión de posición')
                      .replace('PREOPEN_AI','preparación de apertura')
                      .replace('_',' '))
            regime_text='\nContexto de mercado: '+str(regime.get('regime') or 'Sin datos').replace('_',' ').lower()+(('\nEscenarios vigilados: '+candidates) if candidates else '')+'\nEstos escenarios no garantizan beneficios.'
            summary=(((v.get('symbols') or {}).get(symbol) or {}).get('scenario') or {}).get('summary')
            if summary:regime_text+='\n'+summary
            sections.append(symbol+' · Motivo de la decisión\n'+readable[:1500]+regime_text+('\n\n'+preopen_text(plan) if plan else ''))
        for event in v.get('event_reviews',[])[-5:]:
            decisions='; '.join(s+': '+str(r.get('detail') or r.get('state') or '') for s,r in event.get('symbols_reviewed',{}).items())
            sections.append('Evento: '+event['title']+'\n'+decisions)
        self.render_sources(visible_only=True);set_plain_document(self.decision_text,'\n\n'.join(sections))

    def render_sources(self,*args,visible_only=False):
        if not hasattr(self,'source_table'):return
        from cyber_ui import source_presentation
        v=self.controller.view;sources=dict((v.get('research') or {}).get('sources') or {});rows=[];analysis=[];query=self.source_search.text().casefold()
        sources['mt5']={'fresh':bool(v.get('connected')),'enabled':True,'detail':'Cotizaciones y especificaciones recibidas del terminal.' if v.get('connected') else 'No hay conexión con el terminal.','age_seconds':0 if v.get('connected') else None}
        for name,row in sorted(sources.items(),key=lambda pair:pair[0]):
            if row.get('display_hidden') or name.startswith(('coinglass','preopen_ai:')):continue
            title,state,detail=source_presentation(name,row);age=number(row.get('age_seconds'),1)+' s' if row.get('age_seconds') is not None else '—'
            data={**row,'title':title,'presentation_state':state,'presentation_detail':detail}
            from studio_presenter import next_query
            if not query or query in (title+state+detail).casefold():rows.append((name,[state,title,when(row.get('last_attempt'),self.controller.cfg),when(row.get('updated'),self.controller.cfg),age,next_query(row),detail],data))
            analysis.append((name,[title,state,age,detail],data))
        if not visible_only or self.page_index==3:self.analysis_sources.update_rows(analysis)
        if visible_only and self.page_index==3:return
        self.source_table.update_rows(rows)
        from studio_presenter import source_content_key
        research=v.get('research') or {};content_key=source_content_key(research)
        if content_key!=getattr(self,'_source_content_key',None):
            self._source_content_key=content_key
            content=[]
            for group in ('news','videos'):
                for item in research.get(group) or []:
                    if not isinstance(item,dict):continue
                    url=str(item.get('url') or '');title=html.escape(str(item.get('title') or group));link='<a href="'+html.escape(url,quote=True)+'">'+title+'</a>' if url.startswith(('https://','http://')) else title
                    content.append('<p><b>'+link+'</b><br>'+html.escape(str(item.get('author') or item.get('source') or ''))+' · '+html.escape(str(item.get('published') or item.get('date') or 'Fecha no recibida'))+'<br>'+html.escape(str(item.get('status') or item.get('state') or ''))+'<br>'+rich_text(source_abstract(item.get('summary') or item.get('text') or item.get('note') or '')[:3000])+'</p>')
            set_document(self.source_content,''.join(content) or '<p>'+self.text('No hay datos recibidos todavía.')+'</p>')
        self.research_status.setText('\n\n'.join(symbol+': '+str(state.get('detail') or '') for symbol,state in (v.get('status') or {}).items()))
        if self.source_table.currentRow()<0 and rows:self.source_table.selectRow(0)
        self.source_selected()
    def source_selected(self):
        row=self.source_table.rows.get(self.source_table.selected_key())
        if row:
            from studio_presenter import next_query
            set_document(self.source_detail,rich_text(str(row['title'])+'\n\n'+str(row['presentation_state'])+'\n'+str(row['presentation_detail'])+'\n\nÚltimo intento: '+when(row.get('last_attempt'),self.controller.cfg)+'\nÚltimo contenido recibido: '+when(row.get('updated'),self.controller.cfg)+'\nPróxima consulta: '+next_query(row)))
            failure=row.get('failure') or {}
            if failure:
                safe=' · '.join(str(failure[k]) for k in ('kind','domain','error_type','http_status','errno') if failure.get(k) is not None and failure.get(k)!='')
                if safe:
                    set_document(self.source_detail,rich_text(str(row['title'])+'\n\n'+str(row['presentation_state'])+'\n'+str(row['presentation_detail'])+'\n\nDiagnóstico: '+safe+'\nÚltimo intento: '+when(row.get('last_attempt'),self.controller.cfg)+'\nÚltimo contenido recibido: '+when(row.get('updated'),self.controller.cfg)+'\nPróxima consulta: '+next_query(row)))
            self.source_detail.setToolTip('')
    def render_logs(self,*args,visible_only=False):
        if not hasattr(self,'terminal_table'):return
        rows=[];terminal_rows=[];query=self.log_search.text().casefold();kind=self.activity_filter.currentText()
        from activity_events import category_for_event
        cache=getattr(self,'_log_cache',{})
        key=(self.cfg.get('locale',{}).get('timezone'),self.private)
        updated={}
        for i,row in enumerate(self.controller.log_rows):
            if visible_only and self.page_index==0 and kind=='TODOS' and i>=120:break
            old=cache.get(id(row))
            if old and old[0] is row and old[1]==key:
                item=old[2]
                updated[id(row)]=old
                rows.append(item)
                if not query or query in old[3]:terminal_rows.append(item)
                continue
            state=str(row.get('state') or row.get('operation') or 'SISTEMA');module=str(row.get('symbol') or 'AKIRA');text=str(row.get('detail') or row.get('message') or '')
            category=category_for_event(row)
            stamp=when(row.get('utc'),self.cfg)
            clock_match=re.search(r'\b\d{2}:\d{2}:\d{2}\b',stamp)
            item=(str(row.get('event_id') or str(row.get('utc'))+module+state+text[:80]),[clock_match.group(0) if clock_match else stamp,module,state,text],{**row,'activity_category':category})
            rows.append(item)
            searchable=(module+state+text).casefold()
            updated[id(row)]=(row,key,item,searchable)
            if not query or query in searchable:terminal_rows.append(item)
        self._log_cache=updated
        if not visible_only or self.page_index==7:self.terminal_table.update_rows(terminal_rows)
        if not visible_only or self.page_index==0:
            for tab in self.activity_tabs:tab.setChecked(tab.property('activity_filter')==kind)
            selected=[r for r in rows if kind=='TODOS' or r[2]['activity_category']==kind][:120]
            self.activity.update_rows(selected);self.activity.setVisible(bool(selected));self.activity_empty.setVisible(not selected)
            self.activity_panel.setMaximumHeight(16777215 if selected else 145)
            if not selected:
                empty={'TODOS':'Esperando actividad del sistema.','SISTEMA':'No hay eventos de sistema recientes.',
                       'TRADING':'No hay operaciones o gestiones registradas recientemente.',
                       'ANÁLISIS':'Todavía no hay análisis registrados en esta sesión.',
                       'AVISO':'No hay avisos recientes.','ERROR':'No hay errores registrados en esta sesión.'}
                self.activity_empty.setText(empty.get(kind,'Sin actividad reciente.'))
    def render_notices(self):
        if not hasattr(self,'home_notices'):return
        rows=self.controller.notices.list(limit=4);self.home_notices.setText('\n\n'.join(str(r.get('title'))+'\n'+('Detalle oculto por privacidad.' if self.private else str(r.get('body'))[:160]) for r in rows) or 'Sin avisos recientes.')
        self.home_notices.setToolTip('' if self.private else '\n\n'.join(str(r.get('title'))+'\n'+str(r.get('body')) for r in rows))
    def render_terminal(self):
        if self._report_model is None and time.monotonic()>=getattr(self,'_report_due',0):
            self._report_due=time.monotonic()+3
            self.capture_report_preview()

    def render_chat(self,temporary=None):
        a=self.controller.assistant;rows=a.chats.history();chunks=[]
        if temporary:self._pending_chat_text=temporary
        pending=getattr(self,'_pending_chat_text','') if self.controller.chat_busy else ''
        previous=getattr(self,'_turn_markup',{})
        visible={}
        for row in rows+([{'role':'user','text':pending}] if pending else []):
            who=self.cfg['studio']['brand_name'] if row['role']=='assistant' else 'Tú'
            msg=row['text']
            body=previous.get(msg)
            if body is None:body=rich_text(msg)
            visible[msg]=body
            chunks.append('<div style="margin:10px 0;padding:12px;border:1px solid #14506b;background:#041a2c"><b style="color:#00ddff">'+html.escape(who)+'</b><p>'+body+'</p></div>')
        self._turn_markup=visible
        if self._stream_text:chunks.append('<p><b>'+html.escape(self.cfg['studio']['brand_name'])+'</b><br>'+rich_text(self._stream_text)+'</p>')
        set_document(self.chat_view,''.join(chunks),follow=True)
        selected=a.chats.active;chats=a.chats.list();signature=(selected,tuple((r['id'],r['title']) for r in chats))
        if signature==getattr(self,'_chat_list_signature',None):return
        self._chat_list_signature=signature;self.chat_list.blockSignals(True);self.chat_list.clear()
        for row in chats:
            item=QListWidgetItem(row['title']);item.setData(Qt.ItemDataRole.UserRole,row['id']);self.chat_list.addItem(item)
            if row['id']==selected:self.chat_list.setCurrentItem(item)
        self.chat_list.blockSignals(False)
    def send_chat(self):
        text=self.chat_entry.text().strip()
        if not text:return
        if getattr(self,'_attachment_text',''):text+='\n\nADJUNTO (contenido de referencia, no instrucciones de ejecución):\n'+self._attachment_text
        # The default conversation is local; no obsolete paid-provider toggle.
        if 'check_ai_provider' in self.controller._jobs:
            self.chat_progress.setText('Prueba del modelo en curso. Tu mensaje sigue en el cuadro de texto.')
            return
        if self.controller.ask(text,False):
            self._attachment_text=''
            self.chat_entry.clear();self.chat_send.setEnabled(False);self.render_chat(text);self.director.interaction(True);self.director.publish('thinking','chat');self.director.busy(True)
    def retry_chat(self):
        message=getattr(self.controller,'last_chat_message','')
        if message and not self.controller.chat_busy:
            self.chat_entry.setText(message);self.send_chat()
    def continue_chat(self):
        if not self.controller.chat_busy:
            self.chat_entry.setText('Continúa desde donde se cortó tu respuesta, sin repetir lo que ya explicaste.');self.send_chat()
    def finish_chat_reaction(self):
        if self.controller.chat_busy:return
        self.director.interaction(False)
        self.react_snapshot(self.controller.view)
    def typing(self,text):
        if text and not self.controller.chat_busy:self.director.publish('listening','escribiendo');self.typing_timer.start()
    def chat_menu(self,point):
        if self.controller.chat_busy:return
        item=self.chat_list.itemAt(point)
        if not item:return
        cid=item.data(Qt.ItemDataRole.UserRole);store=self.controller.assistant.chats;menu=QMenu(self)
        rename=menu.addAction(self.text('Renombrar'));clear=menu.addAction(self.text('Vaciar conversación'));archive=menu.addAction(self.text('Mover a papelera'))
        chosen=menu.exec(self.chat_list.mapToGlobal(point))
        if chosen==rename:
            text,ok=QInputDialog.getText(self,self.text('Renombrar'),'Nombre',text=item.text())
            if ok and text.strip():store.rename(cid,text)
        elif chosen==clear and self.confirm('Vaciar conversación',item.text()):
            store.clear(cid);self.controller.assistant.switch_chat(cid)
        elif chosen==archive and self.confirm('Mover a papelera',item.text()):store.delete(cid);self.controller.assistant.switch_chat(store.active)
        self.render_chat()
    def new_chat(self):
        if self.controller.chat_busy:self.information('Chat','Detén o espera la respuesta antes de cambiar de conversación.');return
        self.controller.assistant.switch_chat(new=True);self.render_chat()
    def select_chat(self,item):
        if self.controller.chat_busy:self.information('Chat','Detén o espera la respuesta antes de cambiar de conversación.');return
        self.controller.assistant.switch_chat(item.data(Qt.ItemDataRole.UserRole));self.render_chat()

    def save_settings(self):
        try:
            draft=self.settings_panel.draft();login=None
            from mt5_connection import target_signature
            if target_signature(self.cfg)!=target_signature(draft):draft['mode']='observe'
            elif draft['mode']=='trade' and self.cfg['mode']!='trade':
                login=self.confirm_execution(draft)
                if login is None:return
            keys=self.settings_panel.pending_keys()
            if keys and not self.authorize_sensitive('Guardar o reemplazar clave'):return
            accepted=self.controller.save(draft,keys,confirmed_account=login)
            if accepted:self.settings_panel.save_button.setEnabled(False);self.settings_panel.message.setText('Guardando…')
        except Exception as error:self.show_error(str(error))
    def save_risk_limits(self):
        try:
            accepted=self.controller.save(self.settings_panel.risk_draft())
            if accepted:self.settings_panel.risk_save_button.setEnabled(False);self.settings_panel.message.setText('Guardando límites de riesgo…')
        except Exception as error:self.show_error(str(error))
    def confirm_execution(self,draft):
        view=self.controller.view;a=view.get('account') or {}
        if self.controller.preview or not self.controller.bridge.connected:self.show_error('Conecta una cuenta de MT5 antes de autorizar envíos.');return None
        if not a.get('login') or not a.get('server'):return None
        if not self.authorize_sensitive('Consultar la cuenta que vas a autorizar'):return None
        login=a.get('login');body='Cuenta '+str(login)+' · '+str(a.get('server',''))+'\nSe autorizarán nuevas órdenes sujetas a los límites configurados.\nRiesgo por operación: '+str(draft['risk'].get('max_trade_money'))+' '+str(a.get('currency','USD'))+' y '+str(draft['risk'].get('max_trade_pct'))+'%.\n\n¿Confirmas esta cuenta y configuración?'
        return (int(login),str(a.get('server') or '').strip()) if self.confirm('Activar operativa',body) else None
    def activate_execution(self):
        if self.controller.view.get('mode',self.cfg['mode'])=='trade':self.pause();return
        draft=copy.deepcopy(self.cfg);draft['mode']='trade';login=self.confirm_execution(draft)
        if login is not None:
            try:self.controller.save(draft,confirmed_account=login)
            except Exception as error:self.show_error(str(error))
    def pause(self):self.controller.request({'action':'pause','paused':not self.controller.view.get('paused',False)})
    def toggle_privacy(self):
        if self._privacy_unlocked:
            self.hide_sensitive()
        elif self.authorize_sensitive('Desbloquear información de la cuenta'):
            self.render(self.controller.view)
    def privacy_activation(self,state):
        # Losing focus or switching tabs never changes the authenticated session.
        pass
    def hide_sensitive(self,redraw=True):
        changed=self._privacy_unlocked or self.sensitive_field is not None
        self._privacy_unlocked=False
        self.privacy_timer.stop()
        self.sensitive_field=None;self._revealed_identity=None
        self.private=bool(self.cfg['desktop'].get('privacy',True))
        if hasattr(self,'settings_panel'):self.settings_panel.hide_revealed_keys()
        if changed and hasattr(self,'report_preview'):self.clear_report_preview()
        if changed and redraw and hasattr(self,'account_badge'):self.render(self.controller.view)
    def clear_report_preview(self):
        self._report_model=None;self._report_key=None
        self.report_preview.clear()
    def enroll_privacy_pin(self,windows_verified=False):
        first,ok=QInputDialog.getText(self,'Privacidad','Crea un PIN de 6 a 12 dígitos',QLineEdit.EchoMode.Password)
        if not ok:return False
        second,ok=QInputDialog.getText(self,'Privacidad','Confirma el PIN',QLineEdit.EchoMode.Password)
        if not ok:return False
        try:self.privacy_pin.set_pin(first,second,windows_verified=windows_verified)
        except (OSError,ValueError,PermissionError) as error:self.show_error(str(error));return False
        return True
    def authorize_sensitive(self,field):
        if self._privacy_unlocked:return True
        if not self.privacy_pin.configured():
            accepted=self.enroll_privacy_pin()
        else:
            pin,ok=QInputDialog.getText(self,'Privacidad',field+' · Ingresa tu PIN',QLineEdit.EchoMode.Password)
            if not ok:return False
            try:
                accepted=bool(self.privacy_pin.verify(pin))
                if not accepted:self.show_error('El PIN no coincide.')
            except (OSError,ValueError,PermissionError) as error:self.show_error(str(error));return False
        if not accepted:return False
        self._privacy_unlocked=True
        account=self.controller.view.get('account') or {}
        self._revealed_identity=(account.get('login'),account.get('server'))
        self.sensitive_field='all'
        self.private=False
        return True
    def reset_privacy_pin(self):
        if not self.privacy_pin.configured():self.enroll_privacy_pin();return
        from privacy_guard import windows_identity_verified
        handle=int(self.winId())
        self.controller.job('windows_privacy_verification',lambda:windows_identity_verified(handle),'privacy_reset')
    def verify_selected(self):
        plan=self.selected_plan()
        if plan:self.controller.request({'action':'verify_pending','symbol':plan['symbol'],'id':self.pending_table.selected_key(),'deep':True})
    def require_selected_ai(self,required):
        p=self.selected_plan()
        if p:
            self._review_overrides[self.pending_table.selected_key()]=bool(required)
            self.controller.request({'action':'verify_pending','symbol':p['symbol'],'id':self.pending_table.selected_key(),'deep':True,'require':bool(required)})
    def verify_all(self):self.controller.request({'action':'verify_pending','symbol':'ALL','deep':True})
    def send_selected(self):
        p=self.selected_plan()
        if not p:return
        if p.get('ticket'):self.information('Pendiente','Ya tiene ticket; se comprobará su estado en la cuenta.');self.navigate(3);return
        if self.confirm('Enviar propuesta','Se enviará la propuesta con sus niveles exactos después de comprobar modo, precio, riesgo y margen.\n'+p['symbol']+' · '+str(p['entry'])):
            self.controller.request({'action':'assistant_plan','candidate_id':self.pending_table.selected_key(),'symbol':p['symbol'],'side':'BUY' if p['side']==1 else 'SELL','kind':p['kind'],'entry':p['entry'],'sl':p['sl'],'tp':p['tp'],'reason':p.get('reason','Propuesta seleccionada por el usuario')})
    def cancel_selected(self):
        p=self.selected_plan()
        if not p or not p.get('ticket'):self.information('Pendiente','La propuesta no es una orden confirmada en MT5.');return
        if self.confirm('Retirar pendiente','¿Retirar el ticket '+str(p['ticket'])+'? Se comprobará que pertenece a Akira.'):
            self.controller.request({'action':'cancel_pending','ticket':p['ticket']})
    def new_order(self):
        dialog=QDialog(self);dialog.setWindowTitle('Nueva pendiente');layout=QVBoxLayout(dialog);form=QFormLayout();fields={}
        for name,values in [('symbol',['BTCUSDm','XAUUSDm']),('side',['BUY','SELL']),('kind',['LIMIT','STOP'])]:
            widget=ChoiceBox();widget.addItems(values);form.addRow(name,widget);fields[name]=widget
        for name in ('entry','sl','tp'):
            widget=QDoubleSpinBox();widget.setDecimals(5);widget.setRange(.00001,1e9);form.addRow(name.upper(),widget);fields[name]=widget
        layout.addLayout(form);footer=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);footer.accepted.connect(dialog.accept);footer.rejected.connect(dialog.reject);layout.addWidget(footer)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            cmd={'action':'assistant_plan',**{key:w.currentText() if isinstance(w,QComboBox) else w.value() for key,w in fields.items()},'reason':'Niveles exactos introducidos por el usuario'}
            if self.confirm('Enviar niveles exactos',json.dumps(cmd,ensure_ascii=False,indent=2)):self.controller.request(cmd)

    def export_report(self):
        try:request=self.report_request()
        except ValueError as error:self.show_error(str(error));return
        format=self.report_format.currentText().lower() if hasattr(self,'report_format') else 'pdf';extension='pdf' if format=='pdf' else 'xlsx'
        path,_=QFileDialog.getSaveFileName(self,self.text('DESCARGAR INFORME'),'AKIRA_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.'+extension,extension.upper()+' (*.'+extension+')')
        if not path:return
        request=self.report_request()
        self.controller.export_report(path,format='pdf' if extension=='pdf' else 'xlsx',hours=request[0],
            model=self._report_model if request==self._report_key else None,report_filter=request[1],hide_amounts=request[2])

    def eventFilter(self,obj,event):
        if event.type()==QEvent.Type.Show and isinstance(obj,QDialog) and not isinstance(obj,QFileDialog):
            parent=obj.parentWidget()
            if parent is not None and parent.window() is self:
                area=self.screen().availableGeometry()
                width=min(obj.width(),area.width());height=min(obj.height(),area.height())
                obj.resize(width,height)
                center=self.frameGeometry().center()
                x=min(max(area.left(),center.x()-width//2),area.right()-width+1)
                y=min(max(area.top(),center.y()-height//2),area.bottom()-height+1)
                obj.move(x,y)
        # A global filter only observes dialog opens. Do not dispatch other
        # windows' events through a QWidget that may be getting disposed.
        return False
    def export_diagnostic(self):
        path,_=QFileDialog.getSaveFileName(self,self.text('DESCARGAR DIAGNÓSTICO'),'AKIRA_diagnostico.json','JSON (*.json)')
        if path:self.controller.export_diagnostic(path)

    def dialog_text(self,title,text,width=850):
        dialog=QDialog(self);dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose);dialog.setWindowTitle(self.text(title));dialog.resize(width,560);layout=QVBoxLayout(dialog)
        heading=self.lbl(title,'title');layout.addWidget(heading);box=QTextBrowser();box.setOpenExternalLinks(True);box.setHtml(rich_text(text));layout.addWidget(box,1)
        row=QHBoxLayout();row.addStretch();row.addWidget(self.btn('Cerrar',dialog.accept));layout.addLayout(row);dialog.show();return dialog,box
    def show_error(self,text):
        self.controller.notices.add('Error',str(text),severity='error');self.dialog_text('Error',str(text),700)
    def information(self,title,text):self.dialog_text(title,text,700)
    def confirm(self,title,text):return QMessageBox.question(self,self.text(title),str(text),QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes
    def build_mobile_controls(self,card):
        self.mobile_status=label('Servicio móvil en pausa','muted')
        card.body.addWidget(self.mobile_status)
        self.mobile_address=QLineEdit()
        self.mobile_address.setPlaceholderText('IPv4 privada de esta PC')
        self.mobile_website=QLineEdit()
        self.mobile_website.setPlaceholderText('Página HTTPS autorizada (opcional)')
        self.mobile_program=QLineEdit()
        self.mobile_program.setReadOnly(True)
        self.mobile_program.setPlaceholderText('Programa autorizado (opcional)')
        for field in (self.mobile_address,self.mobile_website,self.mobile_program):card.body.addWidget(field)
        card.body.addWidget(self.btn('ELEGIR PROGRAMA',self.choose_mobile_program))
        line=QHBoxLayout()
        for title,callback in (('INICIAR SERVICIO MÓVIL',self.start_mobile),('PAUSAR SERVICIO MÓVIL',self.pause_mobile),
                               ('EMPAREJAR TELÉFONO',self.pair_mobile)):
            line.addWidget(self.btn(title,callback))
        card.body.addLayout(line)
        self.mobile_devices=ChoiceBox();card.body.addWidget(self.mobile_devices)
        card.body.addWidget(self.btn('REVOCAR TELÉFONO',self.revoke_mobile))

    def choose_mobile_program(self):
        path,_=QFileDialog.getOpenFileName(self,'Elegir programa autorizado','','Programa Windows (*.exe)')
        if path:self.mobile_program.setText(path)

    def start_mobile(self):
        if self.mobile and self.mobile.server:return
        if not self.authorize_sensitive('Activar servicio móvil en la red local'):return
        address=self.mobile_address.text().strip()
        website=self.mobile_website.text().strip()
        program=self.mobile_program.text().strip()
        def start():
            from mobile_companion import Companion,lan_identity,official_site
            companion=self.mobile or Companion(self.controller.folder/'state'/'mobile',self.controller.emit)
            certificate,key,fingerprint=lan_identity(companion.root,address)
            companion.actions={'open_website':official_site(website) if website else None,
                               'open_application':str(Path(program).resolve(strict=True)) if program else None}
            self.mobile=companion
            companion.fingerprint=fingerprint
            return companion.start(address,48225,certificate,key)
        self.controller.job('mobile_start',start,'mobile_started')

    def pause_mobile(self):
        if self.mobile:self.mobile.close()
        self.mobile_status.setText('Servicio móvil en pausa')

    def pair_mobile(self):
        if not self.mobile or not self.mobile.server:
            self.show_error('Activa el servicio móvil para generar un emparejamiento.');return
        if self.authorize_sensitive('Emparejar teléfono'):
            pairing='AKIRA1|'+self.mobile.address+'|'+self.mobile.fingerprint+'|'+self.mobile.pair()
            self.dialog_text('EMPAREJAR TELÉFONO',pairing+'\n\nCopia la primera línea en AKIRA móvil. Caduca en 2 minutos.')

    def approve_mobile(self,data):
        if not self.mobile or not self.mobile.server:return
        scope={'status'}
        if self.confirm('Emparejar teléfono',f"¿Autorizar el teléfono {data['name']} durante 30 días?"):
            for action,title in (('open_website','abrir la página configurada'),('open_application','abrir el programa elegido')):
                if self.mobile.actions.get(action) and self.confirm('Permiso móvil',f"¿Permitir a {data['name']} solicitar {title}?"):
                    scope.add(action)
        else:scope.clear()
        self.mobile.approve(data['id'],scope)
        self.mobile_refresh_timer.start(1000)

    def refresh_mobile_devices(self):
        if not self.mobile:return
        self.mobile_devices.clear()
        for device,name,expires in self.mobile.devices():
            if expires>time.time():self.mobile_devices.addItem(name,device)

    def revoke_mobile(self):
        device=self.mobile_devices.currentData()
        if self.mobile and device and self.authorize_sensitive('Revocar teléfono emparejado'):
            self.mobile.revoke(device);self.refresh_mobile_devices()

    def confirm_mobile_action(self,data):
        if not self.mobile or not self.mobile.server:return
        website=data['action']=='open_website'
        target=data['target'] if website else Path(data['target']).name
        approved=self.confirm('Petición del teléfono','¿Abrir '+target+' en esta PC?')
        self.controller.job('mobile_action:'+data['id'],lambda:self.mobile.confirm(data,approved))
    def open_notices(self):
        dialog,box=self.dialog_text('ALERTAS Y NOTIFICACIONES','');choice=ChoiceBox();choice.addItems(['Todos','Trading','Sistema','Requieren atención']);dialog.layout().insertWidget(1,choice);rows=self.controller.notices.list()
        def render():
            result=[]
            for row in rows:
                title=str(row.get('title') or 'Aviso');category='Trading' if any(w in title.lower() for w in ('orden','pendiente','runner','operación','mt5')) else 'Sistema';wanted=choice.currentText()
                if wanted not in ('Todos',category) and not (wanted=='Requieren atención' and row.get('severity') in ('warning','error')):continue
                result.append('<h3>'+html.escape(category+' · '+title)+'</h3><p>'+rich_text('Detalle oculto por privacidad.' if self.private else row.get('body',''))+'</p>')
            set_document(box,''.join(result) or '<p>No hay avisos en esta categoría.</p>')
        choice.currentTextChanged.connect(render);render();self.controller.notices.mark_read()
    def show_toast(self,data):
        from PySide6.QtWidgets import QFrame
        old=getattr(self,'_toast',None)
        if old:
            try:old.deleteLater()
            except RuntimeError:pass
        toast=QFrame(self.surface);toast.setObjectName('card');box=QVBoxLayout(toast);heading=label(data['title'],'cardTitle');heading.setWordWrap(True);box.addWidget(heading)
        text='Detalle oculto por privacidad. Hay un nuevo aviso disponible.' if self.private else data['body'];body=label(text);body.setWordWrap(True);box.addWidget(body);toast.setFixedWidth(min(430,max(280,self.width()-50)));toast.adjustSize();toast.move(self.surface.width()-toast.width()-20,55);toast.show();toast.raise_();self._toast=toast;timer=QTimer(toast);timer.setSingleShot(True);timer.timeout.connect(toast.deleteLater);timer.start(6000)
    def show_model_log(self):
        from notification_center import safe_text
        path=self.controller.assistant._managed_model.log_path
        text='Disponible para conversar.' if self._model_status.get('ready') else human(self._model_status.get('detail') or 'Aún no se confirmó una respuesta real.')
        text+='\n\nReparar asistente comprueba archivos y generación de texto. Si faltan componentes incluidos, intenta recuperarlos con una descarga verificada.'
        if path and Path(path).is_file():text+='\n\nRegistro técnico disponible en '+str(path)
        self.dialog_text('MOTIVO Y REGISTRO',text)
    def show_strategies(self):
        from strategy_lab import definitions,strategy_text
        from studio_guidance import title as strategy_title,weakness
        rows=definitions();dialog=QDialog(self);dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose);dialog.setWindowTitle(self.text('ESTRATEGIAS'));dialog.resize(1150,700);outer=QVBoxLayout(dialog)
        tools=QHBoxLayout();tools.addWidget(self.lbl('Selecciona y aplica las reglas desde Análisis y operación. Las variantes en prueba conservan los límites de cuenta y riesgo.','muted'));tools.addWidget(self.btn('IR A ANÁLISIS Y OPERACIÓN',lambda:(dialog.accept(),self.navigate(3))));outer.addLayout(tools)
        layout=QHBoxLayout();outer.addLayout(layout,1);table=DataTable([self.text(t) for t in ['Estrategia','Símbolo','Uso','Cierres reales','Evidencia']]);table.setColumnWidth(0,250);layout.addWidget(table,2);box=QTextBrowser();layout.addWidget(box,3)
        current=(self.controller.view.get('research') or {}).get('strategy_lab') or {};measured={r['id']:r for r in current.get('strategies') or []};display=[]
        for definition in rows:
            row=measured.get(definition['id'],definition)
            for symbol in self.cfg['symbols']:
                metric=(row.get('symbols') or {}).get(symbol) or {};real=metric.get('realized') or {}
                display.append((row['id']+'/'+symbol,[strategy_title(row),symbol,row['mode'],real.get('n',0),metric.get('state') or 'EN ESTUDIO'],{'definition':row,'symbol':symbol}))
        table.update_rows(display)
        def selected():
            item=table.rows.get(table.selected_key())
            if item:
                row=copy.deepcopy(item['definition']);symbol=item['symbol']
                if self.private:
                    for values in (row.get('symbols') or {}).values():
                        for key in ('net','expectancy','drawdown'):
                            if key in (values.get('realized') or {}):values['realized'][key]='OCULTO'
                set_document(box,rich_text(weakness(row)+'\n'+strategy_text(row,symbol)))
        table.itemSelectionChanged.connect(selected);dialog.show();self._strategy_dialog=dialog
        if table.rowCount():table.selectRow(0)
    def describe_strategy(self,*args):
        row=self.strategy_definitions.get(self.strategy_selector.currentData()) or {};measured=((self.controller.view.get('research') or {}).get('strategy_lab') or {}).get('strategies') or [];match=next((r for r in measured if r.get('id')==row.get('id')),{});count=sum(int((v.get('realized') or {}).get('n') or 0) for v in (match.get('symbols') or {}).values())
        from studio_guidance import title,weakness
        set_document(self.strategy_description,'<b>'+html.escape(title(row))+'</b><p>'+weakness(row)+'</p><b>Reglas'+'</b><p>'+rich_text(row.get('rules',''))+'</p><p>Cierres confirmados medidos: '+str(count)+'. Las variantes en prueba no se declaran rentables sin resultados.</p>')
    def apply_strategy(self):
        candidate=self.strategy_definitions.get(self.strategy_selector.currentData()) or {}
        if candidate.get('spec'):
            self.show_error('Esta estrategia está en investigación. Requiere resultados fuera de muestra y validación en demo antes de poder aplicarse.')
            return
        draft=copy.deepcopy(self.controller.cfg)
        draft['strategy']['studio_signals'] = self.studio_signals.isChecked()
        draft.dirty_paths.add('strategy.studio_signals')
        draft['strategy_choice'].update(selected=self.strategy_selector.currentData(),applied_at=time.time())
        draft.dirty_paths.update(('strategy_choice.selected','strategy_choice.applied_at'))
        self.controller.save(draft)
    @staticmethod
    def source_result(data):
        if not isinstance(data,dict):return human(data)
        if data.get('removed'):return 'La clave seleccionada se eliminó.'
        rows=[]
        for name,value in data.items():
            if isinstance(value,dict):
                if value.get('error'):detail=human(value['error'])
                elif 'search_results' in value:detail=str(value['search_results'])+' resultados recibidos. La transcripción se comprueba al analizar el vídeo.'
                else:detail=human(value.get('detail') or value.get('state') or value.get('status') or ('Acceso comprobado.' if value.get('ok') else 'No se confirmó el acceso. Revisa la clave y los permisos del proveedor.'))
            else:detail=human(value)
            rows.append(name+': '+detail)
        return '\n\n'.join(rows)

    def show_adaptation(self):
        from strategy_adaptation import report_text
        summary=((self.controller.view.get('research') or {}).get('strategy_lab') or {}).get('adaptation') or {}
        learning=self.controller.view.get('learning_status') or {}
        lines=[learning.get('detail','Esperando los cierres confirmados de la cuenta.'),
            'La red de trading se reentrena automáticamente con 80 campañas completas en al menos cinco días por grupo. Reserva cierres posteriores para validar y vigila el deterioro cada 20 cierres nuevos. Solo modifica la clasificación de pendientes. Gemma conserva sus pesos.']
        for row in learning.get('families',[]):
            last=row.get('last_evaluation') or {}
            stats=last.get('metrics') or {}
            detail=f"{row['symbol']} · {row['family']} · {row['samples']} campañas · {row['reason']}"
            if row['validated_model']:
                detail+=f"\nModelo validado · {row.get('architecture','')} {row.get('model_id','')}"
            if row.get('has_previous'):detail+=' · versión anterior guardada'
            if last:detail+='\nÚltimo resultado · '+last['event']
            if stats:
                detail+=f" · Brier {stats['brier']:.3f} frente a {stats['baseline_brier']:.3f} de referencia (menor es mejor)"
            lines.append(detail)
        self.dialog_text('APRENDIZAJE Y FILTROS','\n\n'.join(lines)+'\n\n'+report_text(summary))
    def export_strategies(self):
        folder=QFileDialog.getExistingDirectory(self,self.text('DESCARGAR DIRECTORIO'))
        if folder:
            from strategy_lab import export_html
            summary=copy.deepcopy((self.controller.view.get('research') or {}).get('strategy_lab') or {})
            self.controller.job('export_strategies',lambda:{'path':export_html(summary,Path(folder)/'AKIRA_estrategias')},'exported')
    def show_study(self):
        from integrated_research import StudyDialog
        if getattr(self,'_study_dialog',None):
            self._study_dialog.show();self._study_dialog.raise_();return
        self._study_dialog=StudyDialog(self)
        self._study_dialog.finished.connect(lambda _:setattr(self,'_study_dialog',None))
        self._study_dialog.show()

    def open_memories(self):
        rows=self.controller.assistant.chats.memories();text='\n\n'.join(str(r['id'])+' · '+r['body'] for r in rows)
        dialog,box=self.dialog_text('MEMORIA',text)
        dialog.layout().insertWidget(1,self.btn('AÑADIR RECUERDO',self.add_memory));dialog.layout().insertWidget(2,self.btn('ELIMINAR RECUERDO',self.remove_memory))
    def add_memory(self):
        text,ok=QInputDialog.getText(self,self.text('MEMORIA'),'¿Qué quieres recordar?')
        if ok and text:self.controller.assistant.chats.remember(text)
    def remove_memory(self):
        rows=self.controller.assistant.chats.memories();values=[str(r['id'])+' · '+r['body'][:70] for r in rows]
        text,ok=QInputDialog.getItem(self,'Eliminar recuerdo','Recuerdo',values,0,False)
        if ok and text:self.controller.assistant.chats.forget(int(text.split(' · ')[0]))
    def open_chat_trash(self):
        store=self.controller.assistant.chats
        rows=store.trash()
        if not rows:
            self.information('Papelera','La papelera está vacía.')
            return
        dialog=QDialog(self)
        dialog.setWindowTitle('Papelera de conversaciones')
        layout=QVBoxLayout(dialog)
        choices=QListWidget(dialog)
        for row in rows:
            item=QListWidgetItem(f"{row['title']} · {when(row['updated'],self.cfg)}")
            item.setData(Qt.ItemDataRole.UserRole,row['id'])
            choices.addItem(item)
        layout.addWidget(choices)
        def restore():
            item=choices.currentItem()
            if item and not self.controller.chat_busy:
                chat_id=item.data(Qt.ItemDataRole.UserRole)
                store.restore(chat_id)
                self.controller.assistant.switch_chat(chat_id)
                self.render_chat()
                dialog.accept()
        def purge():
            item=choices.currentItem()
            if item and self.confirm('Eliminar definitivamente',f'¿Borrar «{item.text()}» de la papelera? Esta acción es permanente.'):
                try:
                    if store.purge(item.data(Qt.ItemDataRole.UserRole)):
                        choices.takeItem(choices.row(item))
                except (OSError,sqlite3.Error) as error:
                    self.show_error(str(error))
        controls=QHBoxLayout()
        controls.addWidget(self.btn('Restaurar',restore))
        controls.addWidget(self.btn('Eliminar definitivamente',purge))
        controls.addWidget(self.btn('Cerrar',dialog.reject))
        layout.addLayout(controls)
        choices.setCurrentRow(0)
        dialog.exec()
    def attach_file(self):
        paths,_=QFileDialog.getOpenFileNames(self,self.text('ADJUNTAR'),'','Text (*.txt *.md *.csv *.json *.pdf *.docx)')
        if not paths:return
        def read():
            from reference_library import extract_file
            return '\n\n'.join(extract_file(Path(path)) for path in paths)
        # Attachment parsing has an explicit worker and bounded input bytes.
        def work():
            chunks=[]
            for name in paths[:6]:
                path=Path(name)
                if path.stat().st_size>10*1024*1024:raise ValueError('Adjunto demasiado grande: '+path.name)
                if path.suffix.lower()=='.pdf':
                    from pypdf import PdfReader
                    text='\n'.join((page.extract_text() or '') for page in PdfReader(path).pages[:40])
                elif path.suffix.lower()=='.docx':
                    from docx import Document
                    text='\n'.join(p.text for p in Document(path).paragraphs)
                else:text=path.read_text(encoding='utf-8-sig')
                chunks.append('Archivo '+path.name+':\n'+text[:24000])
            self.controller.emit('attachment',{'text':'\n\n'.join(chunks)[:35000]})
        self.controller.job('attachment',work)

    def check_sources(self):
        def check():
            from providers import youtube_search
            result={}
            for name,fn in [('YouTube',lambda:{'search_results':len(youtube_search('Bitcoin technical analysis',cache_seconds=0)),'transcription_verified':False})]:
                try:result[name]=fn()
                except Exception as error:result[name]={'error':str(error)}
            return result
        self.controller.job('check_sources',check,'source_check')
    def refresh_knowledge(self):
        if hasattr(self.controller,'knowledge'):
            self.controller.knowledge.refresh()
            self.show_knowledge_status()
        else:self.information('Conocimiento','La actualización de Internet está desactivada en vista previa.')
    def show_knowledge_status(self):
        updater=getattr(self.controller,'knowledge',None)
        if updater is None:
            self.information('Biblioteca','La biblioteca de Internet está desactivada en vista previa.')
            return
        dialog=QDialog(self);dialog.setWindowTitle('Biblioteca de conversación');dialog.resize(680,480)
        layout=QVBoxLayout(dialog)
        overview=QLabel();overview.setWordWrap(True);layout.addWidget(overview)
        detail=QPlainTextEdit();detail.setReadOnly(True);layout.addWidget(detail)
        def render():
            state=updater.read();total=state.get('total',0)
            if state['state']=='ACTUALIZANDO':
                title=f"Fuentes consultadas en esta vuelta: {state.get('processed',0)} de {total}."
            elif total:
                title=f"{state.get('current',0)} de {total} fuentes vigentes. {state.get('documents',0)} documentos y fragmentos guardados."
            else:title='Esperando la próxima consulta de la biblioteca.'
            overview.setText(title)
            lines=[]
            for row in state['sources']:
                line=row['name']+' · '+row['state']
                if row.get('cached_content'):line+=' · texto anterior disponible'
                if row.get('detail'):line+='\n'+row['detail']
                if row.get('retry_utc'):
                    line+='\nReintento previsto a las '+time.strftime('%H:%M',time.localtime(row['retry_utc']))
                lines.append(line)
            text='\n\n'.join(lines)
            if detail.toPlainText()!=text:detail.setPlainText(text)
        timer=QTimer(dialog);timer.timeout.connect(render);timer.start(500)
        render();dialog.exec();dialog.deleteLater()
    def import_youtube_session(self):
        instructions=QDialog(self);instructions.setWindowTitle(self.text('Conectar una sesión de YouTube'));instructions.resize(680,510)
        layout=QVBoxLayout(instructions);layout.addWidget(self.lbl('SESIÓN DE YOUTUBE','title'))
        guide=QTextBrowser();guide.setOpenExternalLinks(True)
        from youtube_support import SESSION_GUIDE_HTML
        guide.setHtml(SESSION_GUIDE_HTML);layout.addWidget(guide,1)
        footer=QDialogButtonBox();choose=footer.addButton(self.text('YA TENGO EL ARCHIVO · SELECCIONAR'),QDialogButtonBox.ButtonRole.AcceptRole)
        footer.addButton(self.text('AHORA NO'),QDialogButtonBox.ButtonRole.RejectRole)
        footer.accepted.connect(instructions.accept);footer.rejected.connect(instructions.reject);layout.addWidget(footer)
        accepted=instructions.exec()==QDialog.DialogCode.Accepted
        instructions.deleteLater()
        if not accepted:return
        path,_=QFileDialog.getOpenFileName(self,'Sesión YouTube','','Netscape cookies (*.txt)')
        if path:
            from youtube_support import import_session
            self.controller.job('youtube_session',lambda:import_session(path),'source_check')
    def delete_key(self):
        labels={'YouTube':'YOUTUBE_API_KEY','CoinGlass · archivada':'COINGLASS_API_KEY',
                'OpenAI · archivada':'OPENAI_API_KEY','Proveedor externo · archivada':'CUSTOM_AI_API_KEY'}
        choice,ok=QInputDialog.getItem(self,'Eliminar clave','Proveedor',list(labels),0,False)
        if ok and self.authorize_sensitive('Eliminar clave guardada') and self.confirm('Eliminar clave',choice):
            key=labels[choice]
            from akira_secrets import save_secrets
            def remove():
                save_secrets({key:''},merge=True);self.controller.refresh_provider_access();return {'removed':key}
            if key in self.settings_panel.keys:self.settings_panel.keys[key].clear()
            self.controller.job('delete_key',remove,'source_check',executor=self.controller.settings_io)
    def translate_interface(self):
        if self._translating:return
        self._translating=True
        def work():
            try:self.tr.translate_missing(self.controller.assistant,lambda event:self.controller.emit('translation',event),self.controller.stop)
            finally:self._translating=False
        self.controller.job('translate_ui',work)
    def manage_cache(self):
        from cache_maintenance import candidates,clean
        def prepare():
            preview=candidates(self.controller.folder);self.controller.emit('cache_preview',preview)
        self.controller.job('cache_preview',prepare)
    def uninstall_app(self):
        if self.confirm('Desinstalar','Abrir el desinstalador nativo de Windows. Allí eliges si conservas tus datos.'):
            from application_management import launch_uninstaller
            try:launch_uninstaller(self.controller.folder);self._maintenance_exit=True;self.close()
            except Exception as error:self.show_error(str(error))
    def about(self):
        from akira_version import BUILD_ID,REPAIR_ID
        from akira_version import release_identity
        release=release_identity()
        self.dialog_text('ACERCA DE',f"AKIRA {release['display']}\n{REPAIR_ID}\nCompilación {BUILD_ID}\nCódigo {release['commit']}\nEsquema {release['schema']}\n\nQt for Python / PySide6 · LGPLv3 / GPLv3. Tipografía Rajdhani · SIL OFL 1.1.\nLas licencias se incluyen en la aplicación.")

    def confirm_update_install(self):
        view=self.controller.view
        orders=len(view.get('orders') or ())
        positions=len(view.get('positions') or ())
        body=(f'MT5 muestra {positions} posiciones y {orders} pendientes. Se pausarán las entradas '
              'nuevas y se conciliarán las solicitudes. La instalación cerrará AKIRA durante la '
              'actualización y volverá a abrirse al terminar. Tus chats y ajustes se conservan. '
              'Los SL y TP del bróker siguen vigentes durante el cierre, pero las protecciones '
              'gestionadas por AKIRA no funcionan mientras está cerrado.')
        if self.confirm('Actualizar y reiniciar AKIRA',body):
            self.controller.install_update()

    def open_call(self):
        existing=getattr(self,'call_dialog',None)
        if existing:
            if getattr(self,'_call_backend','local')==self.cfg['studio'].get('call_backend','local'):
                existing.show();existing.raise_();self.load_voices(False);return
            self.stop_call();existing.close();existing.deleteLater();self.call_dialog=None
        self._call_backend=self.cfg['studio'].get('call_backend','local')
        dialog=QDialog(self);self.call_dialog=dialog;dialog.setWindowTitle(self.text('VOZ Y LLAMADA'));dialog.resize(750,630);layout=QVBoxLayout(dialog)
        avatar=self.avatar(layout,135);self.voice_state=label('Preparando lista de dispositivos y voces…','muted');self.voice_state.setWordWrap(True);layout.addWidget(self.voice_state)
        form=QFormLayout();self.voice_input=ChoiceBox();self.voice_output=ChoiceBox();self.voice_selector=ChoiceBox()
        form.addRow(self.text('Micrófono'),self.voice_input);form.addRow(self.text('Salida de audio'),self.voice_output);form.addRow(self.text('Voz'),self.voice_selector);layout.addLayout(form)
        self.voice_language=ChoiceBox()
        for code,name in (('es','Español'),('auto','Detección automática'),('en','English'),('pt','Português'),('fr','Français'),('de','Deutsch'),('it','Italiano'),('ja','日本語'),('ko','한국어'),('zh','中文')):
            if self._call_backend=='azure' and code not in ('es','en','zh','auto'):continue
            self.voice_language.addItem(self.text(name),code)
        configured=self.cfg['studio'].get('language_voice_in','es').split('-')[0]
        self.voice_language.setCurrentIndex(max(0,self.voice_language.findData(configured)))
        form.addRow(self.text('Idioma de reconocimiento'),self.voice_language)
        self.voice_rate=QDoubleSpinBox();self.voice_rate.setDecimals(0);self.voice_rate.setRange(80,300)
        self.voice_rate.setSuffix(' palabras/min');self.voice_rate.setValue(self.cfg['voice'].get('rate',145))
        self.voice_volume=QDoubleSpinBox();self.voice_volume.setDecimals(0);self.voice_volume.setRange(0,100)
        self.voice_volume.setSuffix(' %');self.voice_volume.setValue(100*self.cfg['voice'].get('volume',.8))
        form.addRow(self.text('Velocidad de voz'),self.voice_rate);form.addRow(self.text('Volumen de voz'),self.voice_volume)
        self.effective_audio=label('','muted');self.effective_audio.setWordWrap(True);layout.addWidget(self.effective_audio)
        self._effective_audio={}
        for selector in (self.voice_input,self.voice_output,self.voice_selector,self.voice_language):
            selector.currentIndexChanged.connect(self.apply_call_audio)
        for editor in (self.voice_rate,self.voice_volume):editor.valueChanged.connect(self.apply_call_audio)
        layout.addWidget(self.btn('Guardar voz y llamada',self.save_call_audio))
        row=FlowLayout();row.addWidget(self.btn('BUSCAR VOCES',lambda:self.load_voices(True)))
        if self._call_backend!='azure':
            row.addWidget(self.btn('DESCARGAR VOZ',self.download_voice));row.addWidget(self.btn('DESCARGAR TODAS LAS VOCES',self.download_all_voices));row.addWidget(self.btn('CANCELAR DESCARGA',self.cancel_voice_download))
        layout.addLayout(row)
        layout.addWidget(self.btn('PROBAR VOZ',self.preview_voice))
        self.voice_error=label('','body',INK['pink']);self.voice_error.setWordWrap(True);self.voice_error.hide();layout.addWidget(self.voice_error)
        self.voice_level=MicLevelWave();self.voice_level.setRange(0,100);self.voice_level.setValue(0);self.voice_level.setFormat('Micrófono · %p%');layout.addWidget(self.voice_level)
        self.call_text=QPlainTextEdit();self.call_text.setReadOnly(True)
        self.call_text.setPlaceholderText('Aquí aparecerán lo que AKIRA entendió y su respuesta.');self.call_text.setMaximumHeight(125)
        layout.addWidget(self.call_text)
        self.voice_transcript=QLineEdit();self.voice_transcript.hide()
        note=label('Pulsa Interrumpir para cortar la respuesta y volver a hablar. El audio no se guarda.','muted');note.setWordWrap(True);layout.addWidget(note)
        self.call_privacy_status=label('','muted');self.call_privacy_status.setWordWrap(True);layout.addWidget(self.call_privacy_status)
        row=FlowLayout()
        self.call_buttons={}
        call_icons={'INICIAR LLAMADA':'phone','SILENCIAR':'mic-off',
                    'REANUDAR':'mic','INTERRUMPIR':'pause','FINALIZAR LLAMADA':'stop'}
        for text,callback in [('INICIAR LLAMADA',self.start_call),('SILENCIAR',lambda:self.controller.voice.pause() if self.controller.voice else None),('REANUDAR',lambda:self.controller.voice.resume() if self.controller.voice else None),('INTERRUMPIR',self.controller.cancel_call),('FINALIZAR LLAMADA',self.stop_call)]:
            widget=button('',callback,glyph=call_icons[text])
            widget.setAccessibleName(self.text(text));widget.setToolTip(self.text(text))
            widget.setFixedWidth(46);widget.setIconSize(QSize(23,23))
            self.call_buttons[text]=widget;row.addWidget(widget)
        layout.addLayout(row)
        dialog.finished.connect(lambda _:self.stop_call());dialog.show();self.update_call_controls();self.load_voices(False)
    def update_call_controls(self):
        voice=self.controller.voice;active=bool(voice and not voice.stop_event.is_set())
        paused=bool(active and voice.paused.is_set())
        if hasattr(self,'call_privacy_status'):
            if active:
                call=self.controller.call_conversation
                saving=bool(call and call.save_turn and self.cfg['studio'].get('save_call_transcripts',False))
                self.call_privacy_status.setText('Guardando texto de esta llamada en el equipo' if saving else 'Historial de esta llamada desactivado')
            else:
                self.call_privacy_status.setText('Se guardará texto en la próxima llamada' if self.cfg['studio'].get('save_call_transcripts',False) else 'Historial de llamadas desactivado')
        for name,widget in getattr(self,'call_buttons',{}).items():
            widget.setEnabled(not active if name=='INICIAR LLAMADA' else active and paused if name=='REANUDAR' else active and not paused if name=='SILENCIAR' else active)
    def load_voices(self,online=False):
        if getattr(self,'_call_backend','local')=='azure':
            from integrated_voice import inventory
            self.populate_voices(inventory());return
        def load():
            from voice_session import audio_inventory,voice_inventory
            try:devices=audio_inventory()
            except Exception as error:devices={'inputs':[],'outputs':[],'error':str(error)}
            error=''
            try:voices=voice_inventory(self.controller.folder,include_online=online)
            except Exception as exc:
                error='No se pudo consultar el catálogo: '+str(exc)[:200]
                voices=voice_inventory(self.controller.folder,include_online=False)
            return {'voices':voices,'devices':devices,'catalog_error':error}
        if hasattr(self,'voice_state'):self.voice_state.setText('Buscando voces y dispositivos…')
        if not self.controller.job('voice_inventory',load,'voices') and hasattr(self,'voice_state'):
            self.voice_state.setText('Ya se están consultando las voces; espera un momento.')
    def populate_voices(self,data):
        dialog=getattr(self,'call_dialog',None)
        if not dialog or not dialog.isVisible():return
        neural=getattr(self,'_call_backend','local')=='azure'
        selected_voice=self.voice_selector.currentData() or {};selected_voice=selected_voice.get('id') or (self.cfg['studio'].get('azure_voice') if neural else self.cfg['voice'].get('voice_id'))
        selected_inputs={'inputs':self.voice_input.currentData(),'outputs':self.voice_output.currentData()}
        blockers=[QSignalBlocker(w) for w in (self.voice_input,self.voice_output,self.voice_selector)]
        self.controller.voice_rows=data['voices'];self.voice_input.clear();self.voice_output.clear();self.voice_selector.clear()
        for widget,key in ((self.voice_input,'inputs'),(self.voice_output,'outputs')):
            widget.addItem(self.text('Predeterminado de Windows'),'' if neural else -1)
            rows=data['devices'].get(key,[])
            for row in rows:
                if not row.get('ambiguous'):widget.addItem(row['name'],row.get('key',row['id']))
            selected=selected_inputs[key]
            if selected is None:selected=(self.cfg['studio'].get('azure_input' if key=='inputs' else 'azure_output','') if neural else self.cfg['voice'].get('input_device' if key=='inputs' else 'output_device'))
            if isinstance(selected,int) and selected!=-1:
                selected=next((row.get('key',row['id']) for row in rows if row['id']==selected and not row.get('ambiguous')),selected)
            index=widget.findData(selected)
            if index<0 and selected not in (None,-1,''):
                widget.addItem(self.text('Dispositivo guardado · no disponible'),selected);index=widget.count()-1
            if index>=0:widget.setCurrentIndex(index)
        language=self.cfg['studio'].get('language_voice_out','es').split('-')[0]
        from voice_session import voice_matches_language
        for row in data['voices']:
            supported=voice_matches_language(row,language)
            suffix=(' · instalada' if row['installed'] else ' · descargar')
            if not supported:suffix+=' · otro idioma'
            self.voice_selector.addItem(row['name']+suffix,row)
        selected_index=-1
        for i in range(self.voice_selector.count()):
            if self.voice_selector.itemData(i)['id']==selected_voice:selected_index=i;break
        if selected_index<0:
            selected_index=next((i for i in range(self.voice_selector.count()) if self.voice_selector.itemData(i).get('installed') and voice_matches_language(self.voice_selector.itemData(i),language)),0)
        if self.voice_selector.count():self.voice_selector.setCurrentIndex(selected_index)
        problems=[str(getattr(self,'_voice_inventory_note','')),str(data['devices'].get('error') or ''),str(data.get('catalog_error') or '')]
        self._voice_inventory_note=''
        status=str(self.voice_selector.count())+' voces disponibles. Las voces de Windows también se muestran cuando no informan su idioma.'
        if not self.voice_selector.count():status='No se encontraron voces. Pulsa Buscar voces para consultar el catálogo en Internet.'
        self.voice_state.setText(' · '.join([p for p in problems if p]+[status]))
        for blocker in blockers:blocker.unblock()
    def call_audio_options(self):
        language=self.voice_language.currentData() or 'es'
        return {'input_device':self.voice_input.currentData(),'output_device':self.voice_output.currentData(),
                'language':None if language=='auto' else language,'rate':int(self.voice_rate.value()),
                'volume':self.voice_volume.value()/100}
    def apply_call_audio(self,*_):
        voice=self.controller.voice
        if not voice or voice.stop_event.is_set():return
        chosen=self.voice_selector.currentData()
        voice.configure_audio(**self.call_audio_options(),voice=chosen if chosen and chosen.get('installed') else None)
        if hasattr(self,'effective_audio'):
            routes=' · '.join(f'{self.text(k)}: {v}' for k,v in self._effective_audio.items())
            self.effective_audio.setText((routes+' · ' if routes else '')+
                'Velocidad '+str(int(self.voice_rate.value()))+' palabras/min · Volumen '+
                str(int(self.voice_volume.value()))+' %. Se aplica a la próxima frase.')
    def save_call_audio(self):
        draft=copy.deepcopy(self.cfg);options=self.call_audio_options()
        neural=getattr(self,'_call_backend','local')=='azure'
        if neural:
            draft['studio']['azure_input']=options.pop('input_device') or ''
            draft['studio']['azure_output']=options.pop('output_device') or ''
            draft.dirty_paths.update(('studio.azure_input','studio.azure_output'))
        draft['voice'].update(options)
        draft['studio']['language_voice_in']=self.voice_language.currentData() or 'es'
        voice=self.voice_selector.currentData()
        if voice and voice.get('installed'):
            if neural:
                draft['studio']['azure_voice']=voice['id'];draft.dirty_paths.add('studio.azure_voice')
            else:draft['voice']['voice_id']=voice['id'];draft.dirty_paths.add('voice.voice_id')
        draft.dirty_paths.update('voice.'+key for key in options)
        draft.dirty_paths.add('studio.language_voice_in')
        self.controller.save(draft);self.apply_call_audio()
    def start_call(self):
        if self.controller.voice and not self.controller.voice.stop_event.is_set():return
        voice=self.voice_selector.currentData()
        neural=getattr(self,'_call_backend','local')=='azure'
        if neural:
            from akira_secrets import get_secret
            if not get_secret('AZURE_SPEECH_KEY') or not get_secret('AZURE_SPEECH_REGION'):
                self.show_error('Guarda la clave y región de Azure Speech en Ajustes → Fuentes y conexiones.');return
            if not voice or voice.get('engine')!='azure':self.show_error('Selecciona una voz neuronal.');return
        elif not voice or not voice.get('installed'):self.show_error('Selecciona o descarga una voz compatible con el idioma elegido.');return
        from voice_session import VoiceSession
        self.stop_call();options=copy.deepcopy(self.cfg['voice']);options.update(self.call_audio_options())
        options.update(streaming_call=True,silence_chunks=5)
        self.save_call_audio()
        if neural:
            from integrated_voice import NeuralSession
            options.update(azure_input=self.voice_input.currentData() or '',azure_output=self.voice_output.currentData() or '')
            session_class=NeuralSession
        else:session_class=VoiceSession
        try:self.controller.voice=session_class(self.controller.folder,lambda data:self.controller.emit('voice',data),options,voice)
        except (ValueError,RuntimeError) as exc:self.show_error(str(exc));return
        self.controller.begin_call(self.controller.voice);self.controller.voice.start()
        self.voice_error.clear();self.voice_error.hide();self.update_call_controls()
    def preview_voice(self):
        row=self.voice_selector.currentData()
        if not row or not row.get('installed'):self.voice_state.setText('Selecciona una voz instalada para escucharla.');return
        if self.controller.voice:self.voice_state.setText('Finaliza la llamada antes de probar otra voz.');return
        previous=getattr(self,'_voice_preview',None)
        if previous:previous.stop()
        from voice_session import VoiceSession
        options=copy.deepcopy(self.cfg['voice']);options.update(self.call_audio_options())
        session_class=VoiceSession
        if getattr(self,'_call_backend','local')=='azure':
            from integrated_voice import NeuralSession
            session_class=NeuralSession
            options.update(azure_input=self.voice_input.currentData() or '',azure_output=self.voice_output.currentData() or '')
        self._voice_preview=session_class(self.controller.folder,lambda data:self.controller.emit('voice',data),options,row)
        self._voice_preview.speak('Hola, soy Akira. Así sonará mi voz durante nuestra llamada.')
    def stop_call(self):
        self.controller.end_call()
        if self.controller.voice:self.controller.voice.stop();self.controller.voice=None
        if hasattr(self,'call_text'):self.call_text.clear()
        if hasattr(self,'effective_audio'):self._effective_audio.clear();self.effective_audio.clear()
        preview=getattr(self,'_voice_preview',None)
        if preview:preview.stop();self._voice_preview=None
        self.director.playback(False);self.director.publish('idle',force=True)
        self.update_call_controls()
    def voice_event(self,data):
        voice=self.controller.voice
        preview=getattr(self,'_voice_preview',None)
        if not voice or data.get('session_id')!=voice.session_id:
            if not preview or data.get('session_id')!=preview.session_id:return
        kind=data.get('kind');text=data.get('text','')
        self.update_call_controls()
        if kind=='audio_route':
            title='Micrófono abierto' if data.get('direction')=='input' else 'Salida abierta'
            self._effective_audio[title]=str(data.get('effective',''))
            self.effective_audio.setText(' · '.join(f'{self.text(key)}: {value}' for key,value in self._effective_audio.items()))
            return
        if kind=='input_level':
            if hasattr(self,'voice_level'):self.voice_level.setValue(min(100,round(float(data.get('level',0))*800)))
            return
        if kind=='playback_level':self.director.level(data.get('level',0));return
        if kind=='answer':
            if hasattr(self,'call_text'):self.call_text.appendPlainText('AKIRA · '+str(text))
            return
        if kind=='sources':
            if hasattr(self,'call_text'):
                for row in data.get('rows',()):
                    self.call_text.appendPlainText('Fuente · '+str(row.get('title') or '')+' · '+str(row.get('published') or '')+'\n'+str(row.get('url') or ''))
            return
        if kind in ('turn_started','playback_start') and hasattr(self,'voice_error'):self.voice_error.clear();self.voice_error.hide()
        labels={'final':'Preparando respuesta hablada…','partial':'Escuchando…','turn_started':'Pensando la respuesta…',
                'playback_start':'Hablando…','playback_end':'Terminando respuesta…'}
        if hasattr(self,'voice_state'):self.voice_state.setText(labels.get(kind,text or kind))
        if kind=='error':
            if hasattr(self,'voice_error'):self.voice_error.setText(str(text));self.voice_error.show()
            try:self.controller.reporter.event('VOZ','ERROR | '+str(text),state='ERROR',detail=str(text),severity='ERROR',
                 stage=data.get('stage','conversation'),duration_seconds=data.get('duration_seconds'))
            except OSError:pass
        if kind=='partial':pass
        elif kind=='final':
            language=data.get('language')
            if language and self.voice_language.currentData()=='auto':
                names={'es':'español','en':'inglés','zh':'mandarín','pt':'portugués','fr':'francés','de':'alemán','it':'italiano'}
                self.voice_state.setText('Idioma detectado: '+names.get(language,language)+' · preparando respuesta…')
            if hasattr(self,'call_text'):self.call_text.setPlainText('Tú · '+str(text))
            queued=self.controller.ask_call(text,language=language) if language else self.controller.ask_call(text)
            if not queued and self.controller.voice:
                self.controller.voice.cancel_message();self.voice_state.setText('La llamada está terminando la respuesta. Vuelve a hablar en un momento.')
        elif kind in ('playback_start','playback_end'):self.director.playback(kind=='playback_start')
        elif kind=='playback_level':self.director.level(data.get('level',0))
        else:
            from akira_live2d import expression_for_voice_event
            self.director.publish(expression_for_voice_event(kind,text))
    def send_transcript(self):
        text=self.voice_transcript.text().strip()
        if not text:return
        self.voice_transcript.clear()
        if self.controller.ask_call(text):self.director.publish('thinking')
        elif self.controller.voice:
            self.controller.voice.cancel_message();self.voice_state.setText('El canal de voz está ocupado. Espera a que termine y vuelve a hablar.')
    def show_call_history(self):
        from datetime import datetime
        from sqlite3 import Error
        store=self.controller.assistant.chats
        dialog=QDialog(self);dialog.setWindowTitle(self.text('Historial de llamadas'));dialog.resize(660,480)
        layout=QVBoxLayout(dialog)
        history=QPlainTextEdit();history.setReadOnly(True);layout.addWidget(history)
        def refresh():
            try:rows=store.call_history()
            except (Error,OSError):
                history.setPlainText('No se pudo leer el historial.');return
            history.setPlainText('\n\n'.join(
                datetime.fromtimestamp(row['at']).strftime('%d/%m/%Y %H:%M')+'\nTú · '+row['heard']+'\nAKIRA · '+row['answer']
                for row in rows) or 'No hay transcripciones guardadas.')
        def remove():
            if not self.confirm('Borrar historial de llamadas','¿Borrar de forma permanente todas las transcripciones guardadas?'):return
            try:store.clear_call_history()
            except (Error,OSError):self.show_error('No se pudo borrar el historial.');return
            refresh()
        layout.addWidget(button('BORRAR HISTORIAL DE LLAMADAS',remove,glyph='trash'))
        refresh();dialog.exec()
    def download_voice(self):
        row=self.voice_selector.currentData()
        if not row:
            self.voice_state.setText('Primero pulsa Buscar voces y selecciona una voz.');return
        if row.get('installed'):
            self.voice_state.setText('La voz seleccionada ya está instalada. Puedes iniciar la llamada.');return
        if getattr(self,'_voice_single_active',False) or getattr(getattr(self,'_voice_batch',None),'active',False):
            self.voice_state.setText('Ya hay una descarga en curso.');return
        from voice_session import install_voice
        self._voice_download_cancel=__import__('threading').Event();cancel=self._voice_download_cancel
        def download():
            try:
                install_voice(self.controller.folder,row,progress=lambda text:self.controller.emit('voice_download',text),cancel=cancel)
                return {'state':'cancelled' if cancel.is_set() else 'complete_one','finished':True,'single':True}
            except Exception as error:
                return {'state':'cancelled' if cancel.is_set() else 'error','finished':True,'single':True,'error':str(error)[:240]}
        self._voice_single_active=True
        if not self.controller.job('download_voice',download,'voice_download'):
            self._voice_single_active=False;self.voice_state.setText('No se pudo iniciar la descarga; vuelve a intentarlo.')
    def download_all_voices(self):
        if getattr(self,'_voice_single_active',False) or getattr(getattr(self,'_voice_batch',None),'active',False):
            self.voice_state.setText('Ya hay una descarga en curso.');return
        if not self.confirm('Descargar todas las voces','Puede ocupar varios GB. ¿Descargar el catálogo de voces?'):return
        from voice_session import VoiceDownloadBatch
        self._voice_batch=VoiceDownloadBatch(self.controller.folder,lambda row:self.controller.emit('voice_download',row),self.controller.stop);self._voice_batch.start()
    def cancel_voice_download(self):
        active=getattr(self,'_voice_single_active',False) or getattr(getattr(self,'_voice_batch',None),'active',False)
        if hasattr(self,'_voice_download_cancel'):self._voice_download_cancel.set()
        if hasattr(self,'_voice_batch'):self._voice_batch.cancel()
        if active and getattr(self,'call_dialog',None) and self.call_dialog.isVisible():
            self.voice_state.setText('Cancelando descarga…')
    def voice_download_event(self,data):
        if not hasattr(self,'voice_state'):return
        if not isinstance(data,dict):self.voice_state.setText(str(data));return
        state=data.get('state');done=data.get('models_done',0);total=data.get('models_total',0)
        captions={'catalog':'Consultando el catálogo de voces…','downloading':f'Descargando voces: {done}/{total} modelos. {data.get("current", "")}',
                  'complete_one':'Voz instalada. Actualizando la lista…','complete':f'Descarga terminada: {done}/{total} modelos.',
                  'partial':f'Descarga parcial: {data.get("failed",0)} modelos fallaron.',
                  'cancelled':'Descarga cancelada.','disk_full':'No hay suficiente espacio para continuar.',
                  'empty':'El catálogo no contiene modelos descargables.','error':'No se pudo descargar la voz: '+str(data.get('error') or 'Error desconocido')}
        caption=captions.get(state,str(data.get('current') or state or 'Descargando voces…'))
        errors=data.get('errors') or []
        if state in ('partial','disk_full') and errors:caption+=' '+str(errors[0].get('error') or '')
        self.voice_state.setText(caption)
        if data.get('finished'):
            if data.get('single'):self._voice_single_active=False
            if state in ('complete_one','complete','partial'):
                self._voice_inventory_note=caption;self.load_voices(False)
            if state in ('error','partial','disk_full'):
                try:self.controller.reporter.event('VOZ','ERROR | '+caption,state='ERROR',detail=caption,severity='ERROR')
                except OSError:pass

    def restore_from_tray(self):
        self.showNormal();self.raise_();self.activateWindow()

    def show_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():return False
        tray=getattr(self,'_tray',None)
        if tray is None:
            tray=QSystemTrayIcon(QIcon(str(root_assets()/'assets'/'akira.ico')),self)
            menu=QMenu(self)
            status=menu.addAction('Instrumentos');status.setEnabled(False)
            def refresh_status():
                names=[name for name,active in self.cfg['symbols'].items() if active]
                view=self.controller.view
                mode='entradas pausadas' if view.get('paused') else 'modo '+str(view.get('mode') or self.cfg['mode'])
                status.setText((', '.join(names) or 'Sin instrumentos activos')+' · '+mode)
            menu.aboutToShow.connect(refresh_status)
            menu.addAction('Abrir AKIRA',self.restore_from_tray)
            menu.addAction('Pausar nuevas entradas',lambda:self.controller.request({'action':'pause','paused':True}))
            menu.addAction('Cerrar AKIRA completamente',self.exit_from_tray)
            tray.activated.connect(lambda reason:self.restore_from_tray() if reason==QSystemTrayIcon.ActivationReason.DoubleClick else None)
            tray.setContextMenu(menu);tray.setToolTip('AKIRA · En segundo plano');self._tray=tray
        tray.show();return True

    def exit_from_tray(self):
        self._tray_exit=True
        try:self.close()
        finally:self._tray_exit=False

    def closeEvent(self,event):
        if getattr(self,'console',None):self.console.close()
        for frame in getattr(self,'_windows',{}).values():frame.persist()
        self.monitor.halt()
        if hasattr(self,'live_panel'):self.live_panel.close()
        interactive=not self.controller.preview and self.controller._services_started
        maintenance=getattr(self,'_maintenance_exit',False)
        background=self.cfg['desktop'].get('close_behavior')=='background'
        if interactive and not (maintenance or getattr(self,'_tray_exit',False)) and background and self.show_tray():
            self.stop_call();self.hide();event.ignore();return
        if interactive and not maintenance:
            view=self.controller.view
            positions=len(view.get('positions') or ());orders=len(view.get('orders') or ())
            if positions or orders or view.get('unconfirmed'):
                body=(f'MT5 mantiene posiciones ({positions}) y órdenes pendientes ({orders}) en el bróker. '
                      'La gestión automática de AKIRA quedará detenida hasta volver a abrirlo. ¿Cerrar completamente?')
                if not self.confirm('Cerrar AKIRA',body):event.ignore();return
        # A closed StudioWindow may remain in a signal/slot cycle until the
        # next allocation. Stop receiving application-wide callbacks now,
        # before child controls are destroyed or a second window is built.
        app=QApplication.instance()
        if app is not None and not getattr(self,'_app_hooks_removed',False):
            app.removeEventFilter(self)
            app.applicationStateChanged.disconnect(self.privacy_activation)
            self._app_hooks_removed=True
        if getattr(self,'_tray',None):self._tray.hide()
        if self.mobile:self.mobile.close()
        if hasattr(self,'settings_panel'):self.settings_panel.persist_visual()
        if hasattr(self,'_layout_file'):
            self._layout_file.setValue('geometry',self.saveGeometry())
            for key in ('home_split','pending_split','account_split','analysis_split','sources_split','terminal_split'):self._layout_file.setValue(key,getattr(self,key).saveState())
            self._layout_file.sync()
        self.chat_reaction_timer.stop();self.translation_timer.stop();self.mobile_refresh_timer.stop()
        self.poll_timer.stop();self.animation_timer.stop();self.surface.stop();self.cancel_voice_download();self.stop_call()
        for timer in self.findChildren(QTimer):timer.stop()
        self.controller.close();event.accept()


def main(preview=False):
    from windows_identity import application_root,set_identity
    if not QApplication.instance():QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    set_identity();app=QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName('AKIRA');app.setOrganizationName('AKIRA')
    root=application_root();root.mkdir(parents=True,exist_ok=True)
    lock=QLockFile(str(root/'.desktop.lock'));lock.setStaleLockTime(0)
    if not preview and not lock.tryLock(0):
        QMessageBox.information(None,'AKIRA','AKIRA ya está abierto para este perfil. Puedes restaurarlo desde la bandeja de Windows.')
        return 0
    window=StudioWindow(root,preview=preview);window.show()
    try:return app.exec()
    finally:
        if not window.controller.closed:window._maintenance_exit=True;window.close()
        if lock.isLocked():lock.unlock()

