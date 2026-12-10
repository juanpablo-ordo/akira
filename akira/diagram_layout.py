"""Reference composition using the existing live controls and their signals."""
import math
import sys
from pathlib import Path
from PySide6.QtCore import Qt,QSize,QTimer,QPointF
from PySide6.QtGui import QPainter,QPen,QColor,QPainterPath,QPixmap
from PySide6.QtWidgets import QLabel,QHBoxLayout,QVBoxLayout,QWidget,QPushButton,QSizePolicy,QGridLayout,QStyledItemDelegate,QStyleOptionViewItem,QHeaderView
from .studio_icons import icon


class VoiceWave(QWidget):
    def __init__(self,brain):
        super().__init__();self.brain=brain;self.setFixedHeight(48)
        self.timer=QTimer(self);self.timer.setInterval(50);self.timer.timeout.connect(self.update)
    def showEvent(self,event):
        super().showEvent(event);self.timer.start()
    def hideEvent(self,event):
        self.timer.stop();super().hideEvent(event)
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c=QColor(self.brain.accent);p.setPen(QPen(c,2))
        active=self.brain.state in ('Hablando','Escuchando')
        level=self.brain.level if active else 0.
        for i in range(39):
            x=self.width()*(i+1)/40;envelope=math.sin(math.pi*(i+1)/40)**2
            height=2+envelope*((4 if active else 14)+level*34)*(0.4+0.6*abs(math.sin(i*1.8+self.brain.motion.phase*4)))
            p.drawLine(QPointF(x,24-height/2),QPointF(x,24+height/2))


class MarketToolbar(QWidget):
    def __init__(self,groups):
        super().__init__();self.groups=groups;self.grid=QGridLayout(self);self.grid.setContentsMargins(0,0,0,0);self.grid.setSpacing(8);self.wide=None
        for i,group in enumerate(groups):
            if i==2:self.grid.addWidget(group,1,0,1,3)
            else:self.grid.addWidget(group,0,i if i<2 else 2)
    def resizeEvent(self,event):
        super().resizeEvent(event);wide=self.width()>=1020
        if wide==self.wide:return
        self.wide=wide
        for group in self.groups:self.grid.removeWidget(group)
        for i,group in enumerate(self.groups):
            if wide:self.grid.addWidget(group,0,i)
            elif i==2:self.grid.addWidget(group,1,0,1,3)
            else:self.grid.addWidget(group,0,i if i<2 else 2)
        for i,stretch in enumerate((2,4,6,1) if wide else (2,4,1,0)):self.grid.setColumnStretch(i,stretch)


class ActivityDelegate(QStyledItemDelegate):
    def paint(self,painter,option,index):
        local=QStyleOptionViewItem(option);local.rect.adjust(13,0,0,0);super().paint(painter,local,index)
        kind=index.siblingAtColumn(1).data();color={'Fuentes':'#30e6a8','Inteligencia':'#d87bff','Ejecución':'#ffd34f','Diagnóstico':'#fa7f88'}.get(kind,'#23ddf4')
        painter.save();painter.setRenderHint(QPainter.RenderHint.Antialiasing);painter.setPen(Qt.PenStyle.NoPen);painter.setBrush(QColor(color));painter.drawEllipse(QPointF(option.rect.left()+6,option.rect.center().y()),3.5,3.5);painter.restore()


def apply_reference_layout(window):
    if getattr(sys,'frozen',False) and not (Path(sys.executable).parent/'components'/'qwen2.5-1.5b-instruct-q4_k_m.gguf').is_file():
        for label in window.findChildren(QLabel):
            if 'Gemma y Qwen están incluidos' in label.text():label.setText('Gemma y Whisper incluidos en este instalador. Qwen es un motor alternativo no instalado.')
        window.model_preference.model().item(2).setEnabled(False)
        if window.model_preference.currentText()=='QWEN':window.model_preference.setCurrentText('AUTO')
        for button in window.findChildren(QPushButton):
            if 'Comparar Gemma y Qwen' in button.text():button.setEnabled(False);button.setToolTip('Qwen no está instalado en esta edición.')
    # Reparenting retains the original brain, state label and all event connections.
    brain=window.home_brain;hero=brain.parentWidget();box=hero.layout()
    box.removeWidget(brain);box.removeWidget(window.home_summary)
    if box.count():
        heading=box.itemAt(0).widget()
        if isinstance(heading,QLabel):box.removeWidget(heading);heading.hide()
    row=QHBoxLayout();row.setSpacing(8);box.addLayout(row,1)
    brain.setMinimumHeight(200);brain.setMinimumWidth(0);row.addWidget(brain,8)
    identity=QVBoxLayout();identity.setSpacing(4);row.addLayout(identity,4);identity.addStretch()
    name=QLabel();name.setAccessibleName('AKIRA AI Trading Engine')
    mark=QPixmap(str(Path(__file__).parent/'assets'/'studio'/'wordmark.png'))
    name.setPixmap(mark.scaledToWidth(155,Qt.TransformationMode.SmoothTransformation))
    name.setAlignment(Qt.AlignmentFlag.AlignCenter);identity.addWidget(name)
    identity.addWidget(VoiceWave(brain));window.home_summary.setProperty('statusChip',True)
    identity.addWidget(window.home_summary);identity.addStretch()
    hero.setProperty('hero',True)
    window.home_brain.show_state=False;window.brain.show_state=False
    main=hero.parentWidget().layout().itemAt(1).layout()
    # The private-account switch has moved into the rail, so the hero is row 1.
    if main and main.count()>=3:
        main.setStretch(0,6);main.setStretch(1,4);main.setStretch(2,2)
    window.home_alerts.setMaximumHeight(45)
    for symbol,value in window.home_prices.items():
        quote=value.parentWidget();quote.setMaximumHeight(105)
        value.setProperty('quote',True)
    # The reference's quick actions are large icon buttons, with unchanged handlers.
    for button in hero.parentWidget().findChildren(QPushButton):
        key={'Nueva revisión':'Reproducir','Pausar entradas':'Detener','Detener nuevas entradas':'Detener','Gestión de riesgo':'Patrimonio','Ver informes':'Informes','Ir a registros':'Registros','Personalizar':'Apariencia'}.get(button.text())
        if key:
            button.setIcon(icon(key,brain.accent));button.setIconSize(QSize(23,23))
            button.setMinimumHeight(30);button.setProperty('quickAction',True)
    window.home_activity.setMinimumHeight(165);window.home_activity.verticalHeader().hide();window.home_activity.setShowGrid(False)
    window.home_activity.setAlternatingRowColors(False)
    window.home_activity.horizontalHeader().hide()
    window.home_activity.verticalHeader().setDefaultSectionSize(28)
    window.home_activity.setColumnHidden(1,True)
    window.home_activity.setItemDelegateForColumn(0,ActivityDelegate(window.home_activity))
    window.home_activity.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Fixed);window.home_activity.setColumnWidth(0,90)
    # Compact reference toolbar, with a second line only on narrower windows.
    page=window.tabs.widget(1).widget()
    toolbar=page.layout().itemAt(0).widget();tools=toolbar.layout();top=tools.itemAt(1).layout()
    modes={'Precio','RSI','MACD','ATR','ADX','Vol. rel.','Volumen'}
    frame_buttons=[];mode_buttons=[];design=[]
    for i in range(top.count()):
        widget=top.itemAt(i).widget()
        if not isinstance(widget,QPushButton):continue
        if widget.text() in modes:mode_buttons.append(widget);widget.setProperty('chartMode',True)
        elif widget.text() in ('Perfil','M15','M30','H1','H4'):frame_buttons.append(widget)
        else:design.append(widget)
    groups=[]
    for name,widgets in (('Instrumento',[window.symbol]),('Temporalidad',frame_buttons),('Modo de gráfico',mode_buttons),('Diseño',design)):
        group=QWidget();box=QVBoxLayout(group);box.setContentsMargins(0,0,0,0);box.setSpacing(3);box.addWidget(QLabel(name));row=QHBoxLayout();row.setSpacing(3);box.addLayout(row)
        for widget in widgets:
            top.removeWidget(widget);row.addWidget(widget)
            if isinstance(widget,QPushButton):widget.setStyleSheet('padding:4px 7px;')
        groups.append(group)
    heading=tools.itemAt(0).widget()
    if heading:heading.hide()
    tools.addWidget(MarketToolbar(groups))

