"""Native Qt widgets shared across Studio pages; content always escaped."""
from collections import deque
from datetime import datetime
from html import escape
from PySide6.QtCore import Qt,QPointF
from PySide6.QtGui import QColor,QPainter,QPen,QPainterPath
from PySide6.QtWidgets import QPlainTextEdit,QTextBrowser,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QWidget
from .readable import readable,value
class ChatView(QTextBrowser):
    def __init__(self):
        super().__init__();self.setOpenExternalLinks(False);self.setOpenLinks(False);self.setReadOnly(True);self.setProperty("conversation",True)
    def appendPlainText(self,text):
        # No HTML from models, attachments or remote sources.
        parts=str(text).split("\nAKIRA: ",1)
        if len(parts)==2 and parts[0].startswith("Tú: "):
            self.appendPlainText(parts[0]);self.appendPlainText("AKIRA: "+parts[1]);return
        user=text.startswith("Tú: ");who="Tú" if user else "AKIRA" if text.startswith("AKIRA: ") else "Sistema"
        body=text[len(who)+2:] if text.startswith(who+": ") else text
        safe=escape(body).replace("\n","<br>");color="#1686aa" if user else "#5372b3"
        self.append('<p style="margin-top:14px;color:'+color+';font-weight:600">'+who+'</p><p style="margin:0 12px 12px 12px">'+safe+'</p>')
        self.verticalScrollBar().setValue(self.verticalScrollBar().maximum())
def table(headers):
    w=QTableWidget(0,len(headers));w.setHorizontalHeaderLabels(headers);w.setAlternatingRowColors(True);w.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);w.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows);w.verticalHeader().hide();w.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch);return w
def fill(w,rows):
    w.setRowCount(len(rows))
    for i,row in enumerate(rows):
        for j,x in enumerate(row):
            item=QTableWidgetItem(str(x));item.setToolTip(str(x));w.setItem(i,j,item)
def event_category(row):
    stage=row.get("stage","")
    if stage=="SOURCE" or stage=="RESEARCH_USED":return "Fuentes"
    if stage in ("AI_REVIEW","AI_RESULT"):return "Inteligencia"
    if stage in ("GATEWAY_CHECK","GATEWAY_RESULT"):return "Ejecución"
    if stage in ("SKIP","FRAME_RESULT") and row.get("code") not in ("RANKED","OK","ALREADY_ACCEPTED_THIS_CANDLE"):return "Diagnóstico"
    return "Análisis"
class Sparkline(QWidget):
    def __init__(self):
        super().__init__();self.asset="";self.bars=[];self.colors={"accent":"#23ddf4","green":"#44e5b5","red":"#ff6d89","bg":"#031326"};self.setMinimumHeight(58);self.setMaximumHeight(92)
    def set_palette(self,c):self.colors=dict(c);self.update()
    def set_data(self,bars,frame,mode):self.bars=list(bars[-90:]);self.update()
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if len(self.bars)<2:
            p.setPen(QColor(self.colors.get("muted","#88a9bf")));p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,"Sin serie de precios");return
        values=[b.c for b in self.bars];lo=min(values);span=max(max(values)-lo,1e-9);w=self.width()-12;h=self.height()-14;path=QPainterPath()
        for i,v in enumerate(values):
            x=6+w*i/(len(values)-1);y=7+h*(1-(v-lo)/span)
            if i==0:path.moveTo(x,y)
            else:path.lineTo(x,y)
        color=self.colors.get("secondary",self.colors["accent"]) if self.asset=="XAUUSDm" else self.colors["green"]
        p.setPen(QPen(QColor(color),2));p.drawPath(path)

