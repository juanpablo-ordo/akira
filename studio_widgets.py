"""Native, high-DPI Studio components. Painting never enters the broker actor."""
from __future__ import annotations
import math,time
from functools import lru_cache
from collections import OrderedDict
from pathlib import Path
from PySide6.QtCore import Qt,QRectF,QPointF,QTimer,QSize,QVariantAnimation
from PySide6.QtGui import QColor,QPainter,QPen,QLinearGradient,QPainterPath,QPixmap,QImage,QFont,QIcon
from PySide6.QtWidgets import QWidget,QFrame,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QSizePolicy,QCheckBox,QStyledItemDelegate,QProgressBar

INK={'bg':'#020c18','panel':'#041426','line':'#164762','cyan':'#00ddff','pink':'#ff2585','green':'#00e8b5','amber':'#ffc548','text':'#e8f3ff','muted':'#80acc9'}

@lru_cache(maxsize=160)
def icon(name,color='#00ddff',size=22):
    pix=QPixmap(size*2,size*2);pix.fill(Qt.GlobalColor.transparent)
    p=QPainter(pix);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.scale(size/24*2,size/24*2)
    p.setPen(QPen(QColor(color),1.6,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin));p.setBrush(Qt.BrushStyle.NoBrush)
    if name=='bitcoin':
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#f7931a'));p.drawEllipse(QRectF(1,1,22,22));p.setPen(QPen(QColor('#fff4d9'),1.5));p.setFont(QFont('Rajdhani',17,QFont.Weight.Bold));p.drawText(QRectF(1,-1,22,25),Qt.AlignmentFlag.AlignCenter,'B');p.drawLine(10,3,10,6);p.drawLine(13,3,13,6);p.drawLine(10,18,10,21);p.drawLine(13,18,13,21)
    elif name=='gold':
        p.setPen(QPen(QColor('#f6c34c'),1));p.setBrush(QColor('#e6a624'))
        for x,y in ((8,2),(2,12),(13,12)):p.drawPolygon([QPointF(x+2,y),QPointF(x+8,y),QPointF(x+10,y+8),QPointF(x,y+8)])
        p.setPen(QPen(QColor('#fff2ad'),1));p.drawLine(11,4,15,4);p.drawLine(5,14,9,14);p.drawLine(16,14,20,14)
    elif name in ('chart','trading','analysis'):
        for x,h in ((5,8),(11,15),(17,11)):p.drawRoundedRect(QRectF(x,21-h,3,h),.7,.7)
    elif name in ('wallet','account'):
        p.drawRoundedRect(QRectF(3,6,18,15),2,2);p.drawPolyline([QPointF(4,6),QPointF(15,2),QPointF(17,6)])
        p.drawRoundedRect(QRectF(15,11,7,5),1,1);p.drawPoint(18,13)
    elif name in ('pending','report','file'):
        p.drawPolyline([QPointF(6,2),QPointF(15,2),QPointF(20,7),QPointF(20,22),QPointF(5,22),QPointF(5,2)])
        p.drawPolyline([QPointF(15,2),QPointF(15,8),QPointF(20,8)])
        for y in (12,16,19):p.drawLine(8,y,16,y)
    elif name=='eye':
        p.drawEllipse(QRectF(2,6,20,12));p.drawEllipse(QRectF(9,9,6,6))
    elif name in ('mic','mic-off'):
        p.drawRoundedRect(QRectF(9,2,6,13),3,3);p.drawArc(QRectF(6,7,12,12),180*16,180*16)
        p.drawLine(12,19,12,22);p.drawLine(8,22,16,22)
        if name=='mic-off':p.drawLine(3,21,21,3)
    elif name=='pause':
        p.drawRect(QRectF(5,4,5,16));p.drawRect(QRectF(14,4,5,16))
    elif name=='stop':
        p.drawRoundedRect(QRectF(5,5,14,14),2,2)
    elif name=='play':
        p.drawPolygon([QPointF(6,3),QPointF(21,12),QPointF(6,21)])
    elif name=='trash':
        p.drawLine(4,6,20,6);p.drawPolyline([QPointF(9,6),QPointF(9,3),QPointF(15,3),QPointF(15,6)])
        p.drawPolyline([QPointF(6,7),QPointF(7,21),QPointF(17,21),QPointF(18,7)])
        p.drawLine(10,10,10,17);p.drawLine(14,10,14,17)
    elif name=='phone':
        p.drawPolyline([QPointF(4,3),QPointF(8,2),QPointF(10,7),QPointF(7,10),QPointF(14,17),QPointF(17,14),QPointF(22,17),QPointF(21,21),QPointF(17,22),QPointF(9,17),QPointF(3,9),QPointF(4,3)])
    elif name=='chat':
        p.drawRoundedRect(QRectF(2,3,20,15),5,5);p.drawPolyline([QPointF(7,18),QPointF(5,22),QPointF(13,18)])
    elif name=='sources':
        p.drawEllipse(QRectF(10,8,4,4));p.drawLine(12,12,7,22);p.drawLine(12,12,17,22)
        p.drawArc(QRectF(6,4,12,12),-65*16,310*16);p.drawArc(QRectF(2,0,20,20),-65*16,310*16)
    elif name=='terminal':
        p.drawRoundedRect(QRectF(2,3,20,16),2,2);p.drawLine(8,22,16,22);p.drawLine(12,19,12,22)
        p.drawPolyline([QPointF(5,7),QPointF(8,10),QPointF(5,13)]);p.drawLine(11,13,16,13)
    elif name=='bell':
        p.drawArc(QRectF(6,3,12,15),0,180*16);p.drawPolyline([QPointF(6,10),QPointF(5,17),QPointF(3,19),QPointF(21,19),QPointF(19,17),QPointF(18,10)])
        p.drawArc(QRectF(10,19,4,4),180*16,180*16)
    elif name=='shield':
        p.drawPolygon([QPointF(12,2),QPointF(21,6),QPointF(19,16),QPointF(12,22),QPointF(5,16),QPointF(3,6)])
        p.drawPolyline([QPointF(8,12),QPointF(11,15),QPointF(16,9)])
    elif name=='bolt':p.drawPolygon([QPointF(13,1),QPointF(4,13),QPointF(11,13),QPointF(9,23),QPointF(21,9),QPointF(13,9)])
    elif name=='layers':
        for y in (3,8,13):p.drawPolyline([QPointF(2,y+5),QPointF(12,y),QPointF(22,y+5),QPointF(12,y+10),QPointF(2,y+5)])
    elif name=='refresh':
        p.drawArc(QRectF(3,3,18,18),35*16,285*16);p.drawPolyline([QPointF(21,2),QPointF(21,8),QPointF(15,8)])
    elif name=='clock':p.drawEllipse(QRectF(2,2,20,20));p.drawLine(12,5,12,12);p.drawLine(12,12,17,15)
    elif name=='send':p.drawPolygon([QPointF(2,3),QPointF(22,12),QPointF(2,21),QPointF(6,12)]);p.drawLine(6,12,22,12)
    elif name=='settings':
        p.drawEllipse(QRectF(7,7,10,10));p.drawEllipse(QRectF(10,10,4,4))
        for a in range(0,360,45):
            r=math.radians(a);p.drawLine(QPointF(12+8*math.cos(r),12+8*math.sin(r)),QPointF(12+11*math.cos(r),12+11*math.sin(r)))
    else:p.drawEllipse(QRectF(3,3,18,18));p.drawLine(12,7,12,13);p.drawPoint(12,17)
    p.end();pix.setDevicePixelRatio(2);return QIcon(pix)

def label(text='',role='body',color=None):
    w=QLabel(str(text));w.setProperty('role',role);w.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    if color:w.setStyleSheet('color:'+color+';background:transparent;border:0;')
    return w

def button(text,callback=None,kind='',glyph=None):
    w=QPushButton(str(text));w.setProperty('kind',kind);w.setCursor(Qt.CursorShape.PointingHandCursor)
    w.setMinimumHeight(35)
    if callback:w.clicked.connect(callback)
    if glyph:w.setIcon(icon(glyph,'#e8f3ff' if kind=='primary' else INK['cyan']));w.setIconSize(QSize(20,20))
    return w

class Toggle(QCheckBox):
    """Native accessible checkbox with an unambiguous moving switch thumb."""
    def sizeHint(self):return QSize(48,26)
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(self.width()-44,3,42,21);p.setPen(QPen(QColor(INK['cyan'] if self.isChecked() else '#29627c'),1));p.setBrush(QColor(INK['cyan'] if self.isChecked() else '#102c40'));p.drawRoundedRect(r,10,10)
        p.setBrush(QColor('#ffffff' if self.isEnabled() else '#71828b'));p.setPen(Qt.PenStyle.NoPen);p.drawEllipse(QRectF(r.left()+(23 if self.isChecked() else 3),r.top()+3,15,15))
        if self.hasFocus():p.setPen(QPen(QColor(INK['cyan']),1,Qt.PenStyle.DotLine));p.setBrush(Qt.BrushStyle.NoBrush);p.drawRoundedRect(r.adjusted(-2,-2,2,2),11,11)
    def hitButton(self,pos):return self.rect().contains(pos)

class Card(QFrame):
    def __init__(self,title='',glyph='',accent='',parent=None):
        super().__init__(parent);self.setObjectName('card');self.setProperty('accent',accent)
        self.setMinimumWidth(0);self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
        self.body=QVBoxLayout(self);self.body.setContentsMargins(13,11,13,12);self.body.setSpacing(9)
        self.heading=QHBoxLayout();self.heading.setSpacing(9)
        if glyph:
            self.symbol=QLabel();self.symbol.setPixmap(icon(glyph,accent or INK['cyan']).pixmap(24,24));self.heading.addWidget(self.symbol)
        self.title=label(title,'cardTitle');self.heading.addWidget(self.title,1);self.body.addLayout(self.heading)
    def paintEvent(self,event):
        super().paintEvent(event) # No decorative stripe mistaken for a status

class Metric(Card):
    def __init__(self,title,glyph,color=INK['cyan']):
        super().__init__('',accent=color);self.body.setSpacing(1);self.body.setContentsMargins(13,10,13,10)
        self.title.hide();self.body.removeItem(self.heading)
        line=QHBoxLayout();line.setSpacing(12);self.body.addLayout(line)
        self.metric_color=color;self.symbol=QLabel();self.symbol.setFixedWidth(40);self.symbol.setAlignment(Qt.AlignmentFlag.AlignCenter);self.symbol.setPixmap(icon(glyph,color,32).pixmap(32,32));line.addWidget(self.symbol)
        values=QVBoxLayout();values.setSpacing(1);self.name_label=label(title,'metricName');self.name_label.setWordWrap(True);self.name_row=QHBoxLayout();self.name_row.addWidget(self.name_label,1);values.addLayout(self.name_row)
        self.value=label('—','metric',color);values.addWidget(self.value)
        self.caption=label('','muted');values.addWidget(self.caption);line.addLayout(values,1)
        self.value.setWordWrap(True);self.caption.setWordWrap(True)
        self.setMinimumHeight(90);self.setMaximumHeight(132)
    def set_action(self,title,callback):
        action=QPushButton(title);action.setMinimumHeight(20);action.setMaximumHeight(22);action.setCursor(Qt.CursorShape.PointingHandCursor)
        action.setStyleSheet('font-size:11px;padding:1px 5px;');action.clicked.connect(callback);self.name_row.addWidget(action);return action
    def paintEvent(self,event):
        super().paintEvent(event) # No fake left-side warning indicator

class DataTable(QTableWidget):
    """Stable keys; changing ages must not reorder rows or lose the selection."""
    def __init__(self,columns):
        super().__init__(0,len(columns));self.columns=columns;self.rows={};self.keys=[]
        self.setHorizontalHeaderLabels(columns);self.verticalHeader().hide();self.verticalHeader().setDefaultSectionSize(38)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);self.setShowGrid(False)
        self.setAlternatingRowColors(True);self.horizontalHeader().setStretchLastSection(True)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel);self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
        for index in range(len(columns)):self.setColumnWidth(index,110 if index else 130)

    def selected_key(self):
        row=self.currentRow();return self.keys[row] if 0<=row<len(self.keys) else None

    def update_rows(self,rows):
        # rows = (stable id, displayed cells, original data). No reset/model rebuild.
        rows=list(rows)
        signature=tuple((str(key),tuple(str(v if v is not None else '—') for v in values[:len(self.columns)])) for key,values,_ in rows)
        # Refresh the underlying facts even if their displayed text is the same.
        # Toggling updates off/on unconditionally repainted entire transparent
        # tables on Windows, including tables without any changed cell.
        if signature==getattr(self,'_display_signature',None):
            self.rows={str(key):data for key,_,data in rows};return
        self._display_signature=signature
        selected=self.selected_key();scroll=self.verticalScrollBar().value();top=self.rowAt(0);anchor=self.keys[top] if 0<=top<len(self.keys) else None;offset=self.rowViewportPosition(top) if top>=0 else 0;self.blockSignals(True)
        desired=[str(k) for k,_,_ in rows]
        structural=desired!=self.keys
        if structural:self.setUpdatesEnabled(False)
        try:
            if desired!=self.keys:
                self.setRowCount(len(rows));self.keys=desired
            self.rows={str(key):data for key,_,data in rows}
            for row,(_,values,_) in enumerate(rows):
                for col,value in enumerate(values[:len(self.columns)]):
                    text=str(value if value is not None else '—');item=self.item(row,col)
                    if item is None:item=QTableWidgetItem();self.setItem(row,col,item)
                    if item.text()!=text:
                        item.setText(text);item.setToolTip(text)
                        color=INK['green'] if text.startswith(('BUY','DISPONIBLE','CONFIRMAD','ACTIVO')) else INK['pink'] if text.startswith(('SELL','ERROR','RECHAZ','DESCART')) else INK['amber'] if text.startswith(('ESPER','EN REVIS','SOLO','NO DISPON')) else INK['text']
                        if item.foreground().color()!=QColor(color):item.setForeground(QColor(color))
            if selected in self.keys and self.currentRow()!=self.keys.index(selected):self.selectRow(self.keys.index(selected))
            if anchor in self.keys:
                scroll=self.verticalScrollBar().value()+self.rowViewportPosition(self.keys.index(anchor))-offset
            self.verticalScrollBar().setValue(scroll)
        finally:
            if structural:self.setUpdatesEnabled(True)
            self.blockSignals(False)

class ActivityDelegate(QStyledItemDelegate):
    def paint(self,painter,option,index):
        painter.save();rect=QRectF(option.rect);text=str(index.data() or '')
        colors={'SISTEMA':INK['green'],'TRADING':INK['cyan'],'ANÁLISIS':INK['cyan'],'AVISO':INK['amber'],'ERROR':INK['pink']}
        category=str(index.siblingAtColumn(1).data() or 'SISTEMA');color=QColor(colors.get(category,INK['cyan']))
        if index.row()%2:painter.fillRect(rect,QColor(0,26,44,120))
        if self.parent().currentRow()==index.row():painter.fillRect(rect,QColor(0,90,130,80))
        painter.setPen(QPen(QColor('#12364e'),.7));painter.drawLine(rect.bottomLeft(),rect.bottomRight());painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if index.column()==0:
            painter.setPen(Qt.PenStyle.NoPen);painter.setBrush(color);painter.drawEllipse(QPointF(rect.left()+13,rect.center().y()),5,5);painter.setPen(QColor(INK['muted']));painter.drawText(rect.adjusted(28,0,0,0),Qt.AlignmentFlag.AlignVCenter,text)
        elif index.column()==1:
            badge=rect.adjusted(5,20,-7,-20);painter.setPen(QPen(color,1));painter.setBrush(QColor(color.red(),color.green(),color.blue(),30));painter.drawRoundedRect(badge,4,4);painter.drawText(badge,Qt.AlignmentFlag.AlignCenter,text)
        else:
            title,_,body=text.partition('\n');painter.setPen(QColor(INK['text']));font=QFont(option.font);font.setBold(True);painter.setFont(font);painter.drawText(rect.adjusted(8,9,-12,-30),Qt.AlignmentFlag.AlignVCenter,painter.fontMetrics().elidedText(title,Qt.TextElideMode.ElideRight,max(10,int(rect.width()-22))))
            font.setBold(False);painter.setFont(font);painter.setPen(QColor(INK['muted']));painter.drawText(rect.adjusted(8,32,-12,-7),Qt.AlignmentFlag.AlignVCenter,painter.fontMetrics().elidedText(body,Qt.TextElideMode.ElideRight,max(10,int(rect.width()-22))))
        painter.restore()


class ActivityFeed(DataTable):
    """Two readable lines per event, sharing the stable-scroll table contract."""
    def __init__(self):
        super().__init__(['Hora','Tipo','Actividad']);self.horizontalHeader().hide();self.verticalHeader().setDefaultSectionSize(68);self.setColumnWidth(0,102);self.setColumnWidth(1,110);self.setItemDelegate(ActivityDelegate(self))
    def update_rows(self,rows):
        presented=[]
        for key,values,data in rows:
            stamp,module,state,detail=values
            from activity_events import category_for_event
            kind=category_for_event(data)
            presented.append((key,[stamp,kind,state+'\n'+detail],data))
        super().update_rows(presented)


class CandleChart(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent);self.bars=[];self.levels={};self.series={};self._signature=None;self._valid_bars=[]
        self._chart_cache=None;self._cache_geometry=None;self._raster_count=0
        self._resize_plot=QTimer(self);self._resize_plot.setSingleShot(True);self._resize_plot.setInterval(120);self._resize_plot.timeout.connect(self.finish_resize)
        from studio059.chart import Chart
        self.plot = Chart()
        self.plot.setParent(self)
        self.plot.setMinimumHeight(0)
        self.plot.hide()
        self.indicator_plots = {}
        for key in ('rsi14', 'macd', 'atr14'):
            pane = Chart()
            pane.setParent(self)
            pane.setMinimumHeight(0)
            pane.hide()
            self.indicator_plots[key] = pane
        self.plot_mode = 'Precio'
        self.plot_frame = 'H1'
        self.setMinimumHeight(180);self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
    def set_data(self,bars,levels=None,series=None,indicator_values=None):
        bars=list(bars or [])[-320:];valid=[]
        for row in bars:
            try:
                values=tuple(float(row.get(key,0)) for key in ('open','high','low','close'))
                if all(math.isfinite(v) for v in values) and values[1]>=values[2]:
                    valid.append((*values,row.get('closed',True)))
            except (AttributeError,ValueError,TypeError):continue
        levels=dict(levels or {});series={name:tuple(values) for name,values in (series or {}).items()}
        signature=(tuple(valid),tuple((r.get('time'),r.get('tick_volume',r.get('volume'))) for r in bars),
                   tuple(sorted(levels.items())),tuple(series.items()),self.plot_mode,self.plot_frame,
                   tuple(sorted((indicator_values or {}).items())),getattr(self.plot,'liquidity',()))
        self.indicator_values=dict(indicator_values or {})
        self.bars=bars
        if signature!=self._signature:
            self._valid_bars=valid;self.levels=levels;self.series=series;self._signature=signature;self._chart_cache=None;self.update()
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'_resize_plot') and self._chart_cache is not None:self._resize_plot.start()
    def finish_resize(self):
        self._cache_geometry=None;self.update()
    def paintEvent(self,event):
        ratio=self.devicePixelRatioF();geometry=(self.width(),self.height(),ratio)
        if self._chart_cache is None or (geometry!=self._cache_geometry and not self._resize_plot.isActive()):
            image=QPixmap(max(1,math.ceil(self.width()*ratio)),max(1,math.ceil(self.height()*ratio)))
            image.setDevicePixelRatio(ratio);image.fill(Qt.GlobalColor.transparent)
            painter=QPainter(image);painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            self._draw_plot(painter);painter.end();self._chart_cache=image;self._cache_geometry=geometry;self._raster_count+=1
        painter=QPainter(self)
        if self._cache_geometry==geometry:painter.drawPixmap(0,0,self._chart_cache)
        else:painter.drawPixmap(QRectF(self.rect()),self._chart_cache,QRectF(self._chart_cache.rect()))
    def set_mode(self,mode):
        self.plot_mode=mode
        self._signature=None
        self._chart_cache=None
        self.update()
    def wheelEvent(self,event):
        self.plot.wheelEvent(event)
        self._chart_cache=None
        self.update()
    def _draw_plot(self,p):
        from studio059.market import Bar
        bars=[];forming=None
        for row in self.bars:
            try:
                bar=Bar(int(row.get('time',0)),*(float(row[k]) for k in ('open','high','low','close')),float(row.get('tick_volume',row.get('volume',0)) or 0))
                if row.get('closed',True):bars.append(bar)
                else:forming=bar
            except (ValueError,TypeError,KeyError):continue
        combined = self.plot_mode == 'Completo'
        self.plot.resize(self.width(), round(self.height()*.52) if combined else self.height())
        self.plot.set_data(bars,self.plot_frame,'Precio' if combined else self.plot_mode)
        # Preserve the curves and exact final values supplied by the actor.
        self.plot.overrides = {name:list((values[:-1] if forming is not None else values)[-len(self.plot.bars):])
                               for name,values in self.series.items()} if self.plot.mode == 'Precio' else {}
        self.plot.forming=forming
        self.plot.set_levels([(str(k),float(v),INK['pink'] if str(k).endswith('SL') else INK['cyan'])
                             for k,v in self.levels.items() if isinstance(v,(float,int))])
        from chart_indicators import oscillator_series
        oscillators=oscillator_series(tuple((b.o,b.h,b.l,b.c) for b in bars)) if combined or self.plot_mode in self.indicator_plots else {}
        def indicator_override(key,pane):
            values=list(oscillators[key][-len(pane.bars):])
            latest=getattr(self,'indicator_values',{}).get(key)
            if values and isinstance(latest,(int,float)) and math.isfinite(latest):values[-1]=latest
            pane.overrides={key:values}
        if self.plot_mode in oscillators:indicator_override(self.plot_mode,self.plot)
        panes=[self.plot]
        if combined:
            for key,pane in self.indicator_plots.items():
                pane.set_data(bars,self.plot_frame,key)
                indicator_override(key,pane)
                pane.forming=forming
                pane.display_zone=self.plot.display_zone
                pane.visible_bars=self.plot.visible_bars
                pane.resize(self.width(),max(1,(self.height()-self.plot.height())//3))
                panes.append(pane)
        top=0
        for index,pane in enumerate(panes):
            pane.show_time_axis=index==len(panes)-1
            pane.axis_width=100
            p.save();p.translate(0,top)
            p.setClipRect(QRectF(0,0,pane.width(),pane.height()))
            pane.draw(p);p.restore()
            top+=pane.height()
    def _draw_legacy_plot(self,p):
        rect=QRectF(self.rect()).adjusted(3,3,-64,-18);p.setPen(QPen(QColor('#10334b'),.6))
        for n in range(1,5):p.drawLine(QPointF(rect.left(),rect.top()+n*rect.height()/5),QPointF(rect.right(),rect.top()+n*rect.height()/5))
        valid=self._valid_bars
        if not valid:p.setPen(QColor(INK['muted']));p.drawText(rect,Qt.AlignmentFlag.AlignCenter,'—');return
        low=min(b[2] for b in valid);high=max(b[1] for b in valid);span=max(1e-8,high-low);low-=span*.08;span*=1.16
        y=lambda value:rect.bottom()-(value-low)/span*rect.height();step=rect.width()/max(1,len(valid))
        for index,(op,hi,lo,cl,closed) in enumerate(valid):
            x=rect.left()+(index+.5)*step;color=QColor(INK['green'] if cl>=op else INK['pink']);p.setPen(QPen(color,1));p.setBrush(color)
            if not closed:
                p.setPen(QPen(QColor('#ffc548'),1,Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawLine(QPointF(x,y(lo)),QPointF(x,y(hi)));p.drawRect(QRectF(x-step*.29,min(y(op),y(cl)),max(1,step*.58),max(1,abs(y(op)-y(cl)))))
        p.setFont(QFont('Rajdhani',10));p.setPen(QColor(INK['muted']))
        for index in range(5):
            value=low+span*index/4;p.drawText(QRectF(rect.right()+6,y(value)-8,58,18),f'{value:,.2f}')
        for n,values in enumerate(self.series.values()):
            p.setPen(QPen(QColor(('#82d4ff','#ffc548','#76c4a6','#cd8bfe')[n%4]),1))
            previous=None
            for index,value in enumerate(values[-len(valid):]):
                if value is None or not low<=value<=low+span:
                    previous=None
                    continue
                point=QPointF(rect.left()+(index+.5)*step,y(value))
                if previous is not None:p.drawLine(previous,point)
                previous=point
        for name,value in self.levels.items():
            if isinstance(value,(int,float)) and low<=value<=low+span:
                style=Qt.PenStyle.SolidLine if name.startswith('MT5 #') else Qt.PenStyle.DashLine if name.startswith('Solicitud') else Qt.PenStyle.DotLine
                color=INK['pink'] if name.endswith('SL') else INK['green'] if name.endswith('TP') else INK['cyan'];p.setPen(QPen(QColor(color),1,style))
                p.drawLine(QPointF(rect.left(),y(value)),QPointF(rect.right(),y(value)))

class AvatarWidget(QWidget):
    def __init__(self,director,asset_root,reduce_motion=False,parent=None):
        super().__init__(parent);self.director=director;self.asset_root=Path(asset_root);self.reduce_motion=reduce_motion
        self.cache=OrderedDict();self.setMinimumSize(140,100)
        self._current=None
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
        from avatar_animation import MotionSprites,PixelSprites
        try:
            self.pixel_states=PixelSprites(self.asset_root)
        except FileNotFoundError:
            self.pixel_states=None
        self.states=None if self.pixel_states else MotionSprites(self.asset_root)
        self._stable_dimensions=None
        self._rescale=QTimer(self);self._rescale.setSingleShot(True);self._rescale.setInterval(120);self._rescale.timeout.connect(self.finish_resize);director.subscribe(self)
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'cortex'): self.cortex.setGeometry(self.rect())
        if hasattr(self,'_rescale') and self._current is not None:self._rescale.start()
    def enable_cortex(self):
        from classic_avatar import ClassicBrain
        self.cortex = ClassicBrain(self)
        self.cortex.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.cortex.setMinimumSize(0, 0)
        self.cortex.setGeometry(self.rect())
        self.cortex.show_state = False
        self.cortex.show()
        self._receive(getattr(self, 'name', 'idle'), getattr(self, 'selected', None))

    def update_cortex(self):
        brain = getattr(self, 'cortex', None)
        if brain is None:
            return
        states = {'idle':'En espera', 'waiting':'En espera', 'thinking':'Pensando',
                  'listening':'Escuchando', 'analyzing':'Analizando', 'happy':'Confirmado',
                  'alert':'Error', 'error':'Error', 'rejected':'Descartado', 'talking':'Hablando'}
        speaking = getattr(self.director, 'playing', False)
        brain.set_state('Hablando' if speaking else states.get(getattr(self, 'name', 'idle'), 'En espera'))
        options = getattr(getattr(self,'fusion_window',self.window()), '_visual_studio', {})
        brain.accent = options.get('accent', '#23ddf4')
        brain.secondary = options.get('secondary', '#ed58cc')
        brain.set_shape(options.get('avatar_shape','Samoyedo'))
        brain.motion.autonomous=options.get('avatar_autonomous',True)
        brain.motion.learn=options.get('avatar_learn',True)
        brain.motion.intensity=max(0.,min(1.,float(options.get('avatar_motion',80))/100))
        brain.motion.speed=max(.5,min(1.8,float(options.get('avatar_speed',100))/100))
        brain.glow=max(0.,min(1.,float(options.get('glow',65))/100))
        brain.requested_fps=options.get('avatar_fps',24)
        brain.set_fps(8 if self.reduce_motion else brain.requested_fps)
        if self.reduce_motion or not brain.isVisible():
            brain.timer.stop()
        elif not brain.timer.isActive():
            brain.timer.start()

    def finish_resize(self):
        self._stable_dimensions=None;self.update()
    def winfo_ismapped(self):return self.isVisible()
    def _receive(self,name,entry,animate=False):
        self.name=name;self.selected=entry
        self.update_cortex()
        self.update()
    def _draw(self):self.update()
    def _loading_ring(self):self.update()
    def _neural_paint(self):
        """Draw a transparent, state-dependent neural molecule, not a bitmap."""
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        options=getattr(self.window(),'_visual_studio',{})
        state=str(getattr(self,'name','idle'))
        online=bool(getattr(self.director,'online',False))
        speaking=bool(getattr(self.director,'playing',False))
        base=QColor(options.get('secondary',INK['pink']) if speaking or state=='happy' else INK['amber'] if not online or state=='alert' else options.get('accent',INK['cyan']) if state in ('thinking','listening','analyzing') else INK['green'])
        power=1.0 if speaking or getattr(self.director,'loading',False) or state in ('thinking','analyzing','listening') else .6
        if not online:power=.3
        phase=0.0 if self.reduce_motion else time.monotonic()*3.0
        # Blink is no longer a cat sprite. A short neural-network pulse keeps
        # the old visible expression-change contract measurable by screenshot.
        blink_active=getattr(self.director,'blink_frame',None) is not None
        if blink_active:
            base=QColor(INK['amber'])
            power=.35
        coords=((.28,.20),(.43,.14),(.59,.15),(.74,.24),(.19,.35),(.36,.32),
                (.52,.33),(.67,.34),(.82,.41),(.16,.52),(.31,.49),(.46,.50),
                (.64,.51),(.81,.59),(.25,.68),(.39,.68),(.55,.69),(.70,.71),
                (.34,.83),(.50,.83),(.63,.83),(.50,.96))
        length=max(1.,min(self.width()*.95,self.height()*.95))
        left=(self.width()-length)/2;top=(self.height()-length)/2
        nodes=[QPointF(left+x*length,top+y*length) for x,y in coords]
        for i,node in enumerate(nodes):
            for j in range(i+1,len(nodes)):
                dx=coords[i][0]-coords[j][0];dy=coords[i][1]-coords[j][1]
                if .010<dx*dx+dy*dy<.052 and (i+j)%4:
                    glow=QColor(base);glow.setAlpha(max(12,int((22+80*(.5+.5*math.sin(phase+i*.4+j*.3)))*power)))
                    p.setPen(QPen(glow,max(.65,length*.004)));p.drawLine(node,nodes[j])
        p.setPen(Qt.PenStyle.NoPen)
        for i,node in enumerate(nodes):
            bright=power*(.6+.4*math.sin(phase-i*.57))
            size=max(1.5,length*(.013+.005*bright))
            halo=QColor(base);halo.setAlpha(max(8,int(48*bright)));p.setBrush(halo);p.drawEllipse(node,size*2.2,size*2.2)
            dot=QColor(base);dot.setAlpha(max(28,int(205*bright)));p.setBrush(dot);p.drawEllipse(node,size,size)
        p.end()
    def paintEvent(self,event):
        if getattr(self,'cortex',None) is not None and not self.cortex.isHidden():
            return
        if getattr(self,'neural_visual',False):
            self._neural_paint();return
        if not hasattr(self,'selected'):return
        available=(max(1,self.width()-10),max(1,self.height()-10))
        # Dragging a window scales the cached pixmap in Qt. Decode/resample once
        # after the final resize, rather than running PIL for every resize event.
        if self._stable_dimensions is None:self._stable_dimensions=available
        width,height=self._stable_dimensions;director=self.director
        state=None;entry=self.selected
        pixel=self.pixel_states if not hasattr(entry,'path') else None
        pixel_key='pixel-motion'
        if hasattr(entry,'path') and director.blink_frame is not None:
            blink=next((item for item in director.catalog.entries if item.state=='blink'),None)
            if blink:entry=blink
        if pixel:
            if director.playing:
                state=6 if director.mouth_level>.12 else 5 if director.mouth_level>.025 else 4
            elif not director.online and not director.interacting:
                state=2
            elif director.blink_frame is not None and not self.reduce_motion:
                state=director.blink_frame
            else:
                from avatar_animation import pixel_expression_sheet
                sheet=pixel_expression_sheet(self.asset_root,getattr(entry,'group',''))
                if sheet:
                    pixel=sheet
                    pixel_key=entry.id
                    state=entry.row*3+entry.column
                elif director.loading or self.name in ('thinking','curious','analyzing','focused'):
                    state=7
                elif self.name in ('happy','celebrating','caring','bullish'):
                    state=8
                elif self.name in ('listening','waking','alert','error'):
                    state=3
                else:
                    state=0
        elif not hasattr(self.selected,'path'):
            state=15 if not director.online and not director.interacting else 14 if self.name=='waking' else int(time.monotonic()*8)%8 if director.loading else 10 if director.blink_frame==2 else 9 if director.blink_frame is not None else 12 if self.name=='listening' else (13 if director.mouth_level>.035 else 8) if director.playing else 8 if self.name in ('idle','waiting') else None
        key=(entry.id if state is None else pixel_key if pixel else 'motion',state,width,height)
        if key not in self.cache:
            image=(pixel or self.states).image(state,width,height) if state is not None else director.catalog.image(entry,width,height)
            image=image.convert('RGBA')
            qimage=QImage(image.tobytes(),image.width,image.height,image.width*4,QImage.Format.Format_RGBA8888).copy()
            self.cache[key]=QPixmap.fromImage(qimage)
            while len(self.cache)>12:self.cache.popitem(last=False)
        self._current=self.cache[key];p=QPainter(self)
        # Qt restores the parent background before painting this transparent child.
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ratio=min(available[0]/self._current.width(),available[1]/self._current.height());width=self._current.width()*ratio;height=self._current.height()*ratio
        target=QRectF((self.width()-width)/2,(self.height()-height)/2,width,height)
        p.drawPixmap(target,self._current,QRectF(self._current.rect()));p.setOpacity(1)


class SignalWave(QWidget):
    """Native animated bars, with colors tied to verified assistant state."""
    def __init__(self,parent=None):
        super().__init__(parent);self.setFixedHeight(32);self.saving=False
        self.status_source='general'
        self.timer=QTimer(self);self.timer.setInterval(32)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer);self.timer.timeout.connect(self.tick)
    def set_saving(self,saving):
        self.saving=bool(saving)
        if self.saving or not self.isVisible():self.timer.stop()
        else:
            profile=getattr(self.window(),'_visual_studio_profile','Equilibrado')
            self.timer.setInterval(250)
            self.timer.start()
        self.update()
    def showEvent(self,event):
        super().showEvent(event);self.set_saving(self.saving)
    def hideEvent(self,event):
        self.timer.stop();super().hideEvent(event)
    def tick(self):
        host=self.window()
        director=getattr(host,'director',None)
        visible=self.isVisible() and not host.isMinimized()
        active=visible and host.isActiveWindow() and director and (director.loading or director.playing or director.interacting)
        interval=55 if active else 500 if visible else 1000
        if self.timer.interval()!=interval:self.timer.setInterval(interval)
        signature=(bool((getattr(getattr(host,'controller',None),'view',{}) or {}).get('connected')),
                   bool((getattr(host,'_model_status',{}) or {}).get('ready')),bool(active))
        if visible and (active or signature!=getattr(self,'_last_state',None)):
            self._last_state=signature
            self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.fillRect(self.rect(),Qt.GlobalColor.transparent)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        director=getattr(self.window(),'director',None)
        theme=getattr(self.window(),'_visual_studio',{})
        active=bool(director and (director.loading or director.playing or director.interacting))
        window=self.window()
        controller=getattr(window,'controller',None)
        if self.status_source=='mt5':
            online=bool((getattr(controller,'view',{}) or {}).get('connected'))
        elif self.status_source=='ai':
            online=bool((getattr(window,'_model_status',{}) or {}).get('ready'))
        else:
            online=bool(director and director.online)
        # Never draw a green "connected" wave from AvatarDirector.online,
        # which describes animation wakefulness, not the broker or LLM.
        color=QColor(theme.get('secondary',INK['pink']) if online and director and director.playing else theme.get('accent',INK['cyan']) if online and active else INK['green'] if online else INK['amber'])
        amplitude=.80 if active else .34
        if director and director.playing:amplitude=max(.32,min(1,.22+float(director.mouth_level)*1.8))
        phase=0 if self.saving or theme.get('reduce_motion') else time.monotonic()*5
        bars=max(9,min(42,self.width()//10));step=self.width()/bars
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(bars):
            wave=.35+.65*abs(math.sin(i*.44+phase))
            envelope=.25+.75*math.sin(math.pi*(i+.5)/bars)
            h=max(2,self.height()*amplitude*wave*envelope)
            shade=QColor(color);shade.setAlpha(95+int(wave*145));p.setBrush(shade)
            p.drawRoundedRect(QRectF(i*step+1,(self.height()-h)/2,max(2,step-3),h),2,2)
        p.end()

class MicLevelWave(QProgressBar):
    """Mic meter with the existing accessible QProgressBar value semantics."""
    def __init__(self,parent=None):
        super().__init__(parent);self.setRange(0,100);self.setValue(0)
        self.setMinimumHeight(32);self.setMaximumHeight(42)
    def paintEvent(self,event):
        p=QPainter(self);p.fillRect(self.rect(),QColor('#051628'))
        theme=getattr(self.window(),'_visual_studio',{})
        color=QColor(theme.get('accent',INK['cyan']))
        level=max(0.,min(1.,self.value()/100))
        bars=max(12,min(42,self.width()//11));step=self.width()/bars
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(bars):
            h=max(3,self.height()*(.20+.6*abs(math.sin(i*.55+level*6)))*(.45+.55*level))
            shade=QColor(color if i/bars<level else QColor('#315366'))
            shade.setAlpha(220 if i/bars<level else 105);p.setBrush(shade)
            p.drawRoundedRect(QRectF(i*step+2,(self.height()-h)/2,max(2,step-4),h),2,2)
        p.end()
