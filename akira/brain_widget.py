"""Lightweight new node visualization; actual UI states, no decorative fake status."""
import math
from PySide6.QtCore import Qt,QTimer,QPointF
from PySide6.QtGui import QColor,QPainter,QPen,QBrush
from PySide6.QtWidgets import QWidget
class Brain(QWidget):
    def __init__(self):
        super().__init__();self.phase=0;self.level=0.;self.state="En espera";self.setMinimumHeight(95)
        self.colors={"En espera":"#7892a5","Escuchando":"#62c9ff","Pensando":"#ba9cff","Hablando":"#6de2bb","Error":"#fa7f88"}
        self.timer=QTimer(self);self.timer.setInterval(90);self.timer.timeout.connect(self.advance)
    def set_fps(self,fps):
        self.timer.setInterval(max(16,round(1000/max(5,min(60,int(fps))))))
    def set_level(self,value):
        self.level=max(0.,min(1.,float(value)));self.update()
    def set_state(self,state):
        if self.state==state:return
        self.state=state
        if state not in ('Hablando','Escuchando'):self.level=0.
        if state in ("Escuchando","Pensando","Hablando") and self.isVisible():self.timer.start()
        else:self.timer.stop()
        self.update()
    def showEvent(self,e):
        super().showEvent(e)
        if self.state in ("Escuchando","Pensando","Hablando"):self.timer.start()
    def hideEvent(self,e):
        self.timer.stop();super().hideEvent(e)
    def advance(self):
        self.phase=(self.phase+.22)%(math.pi*2);self.update()
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c=QColor(self.colors.get(self.state,"#7892a5"));cx=self.width()/2;cy=self.height()/2
        points=[QPointF(cx,cy)]
        for i in range(7):
            angle=math.pi*2*i/7
            points.append(QPointF(cx+55*math.cos(angle),cy+27*math.sin(angle)))
        line=QColor(c);line.setAlpha(100);p.setPen(QPen(line,1.4))
        for i in range(1,len(points)):
            p.drawLine(points[0],points[i]);p.drawLine(points[i],points[1+(i%7)])
        for i,pt in enumerate(points):
            radius=5 if i else 8
            if self.timer.isActive():radius+=1.8*math.sin(self.phase+i*.7)+min(5.,self.level*12)
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(QBrush(c));p.drawEllipse(pt,radius,radius)
        p.setPen(c);p.drawText(8,16,self.state)
