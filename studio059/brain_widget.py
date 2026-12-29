"""Real-time expressive molecular brain rendered by Qt; no GIF or video assets."""
import math,time,random
from PySide6.QtCore import Qt,QTimer,QPointF,QRectF
from PySide6.QtGui import QColor,QPainter,QPen,QBrush,QPainterPath,QRadialGradient,QLinearGradient
from PySide6.QtWidgets import QWidget
from .gestures import Motion
from .avatar_geometry import geometry
from .brain_surface import BrainSurface
class Brain(QWidget):
    def __init__(self,library=None):
        super().__init__();self.motion=Motion(library);self.level=0.;self.state="En espera";self.setMinimumHeight(220)
        self.colors={"En espera":"#23ddf4","Escuchando":"#62c9ff","Pensando":"#ba9cff","Hablando":"#6de2bb","Error":"#fa7f88","Analizando":"#23ddf4","Confirmado":"#44e5b5","Descartado":"#ffc45a"}
        self.accent="#23ddf4";self.secondary="#ed58cc";self.glow=.65;self.timer=QTimer(self);self.timer.setInterval(33);self.timer.timeout.connect(self.advance)
        self.avatar_shape="Cerebro";self.nodes,self.edges,self.outline_count=geometry(self.avatar_shape);self.show_state=True
        self.brain_surface=BrainSurface(self.nodes,self.edges)
    def set_shape(self,shape):
        if shape==self.avatar_shape:return
        self.nodes,self.edges,self.outline_count=geometry(shape);self.avatar_shape=shape;self.update()
    def set_fps(self,fps):self.timer.setInterval(max(16,round(1000/max(5,min(60,int(fps))))))
    def set_level(self,value):self.level=max(0.,min(1.,float(value)));self.update()
    def configure(self,autonomous,learn,intensity,speed,glow,accent,secondary):
        self.motion.autonomous=bool(autonomous);self.motion.learn=bool(learn);self.motion.intensity=intensity;self.motion.speed=speed;self.glow=glow;self.accent=accent;self.secondary=secondary
        if not autonomous:self.motion.active=[]
        self.update()
    def set_state(self,state):
        if state==self.state:return
        self.state=state;self.motion.set_state(state)
        if state not in ("Hablando","Escuchando"):self.level=0.
        self.update()
    def react(self,state):
        if self.motion.autonomous and self.isVisible():self.motion.trigger(state)
    def showEvent(self,e):
        super().showEvent(e);self.motion.last=time.monotonic();self.timer.start()
    def hideEvent(self,e):
        self.timer.stop();super().hideEvent(e)
    def advance(self):
        self.motion.step();self.update()
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.avatar_shape=="Cerebro":
            self.brain_surface.paint(
                p,self.width(),self.height(),self.state,self.motion,self.level,
                QColor(self.accent),QColor(self.secondary),
                QColor(self.colors.get(self.state,self.accent)),self.glow,self.show_state,
            )
            return
        w,h=self.width(),self.height();size=max(1.,min(w/2.65,h/2.55));cx=w*.5;cy=h*.47
        v=self.motion.values;t=self.motion.phase;primary=QColor(self.colors.get(self.state,self.accent));accent=QColor(self.accent);secondary=QColor(self.secondary)
        p.translate(cx,cy+size*(v["bounce"]+.026*math.sin(t*2.1)));p.rotate(math.degrees(v["tilt"])+2*math.sin(t*.9))
        energy=v["energy"]*self.motion.intensity;scale=size*v["spread"]*(1+.022*math.sin(t*2)+.025*self.level)
        def glow(pt,r,c,alpha):
            g=QRadialGradient(pt,r);hot=QColor(c);hot.setAlpha(alpha);cold=QColor(c);cold.setAlpha(0);g.setColorAt(0,hot);g.setColorAt(1,cold);p.setPen(Qt.PenStyle.NoPen);p.setBrush(QBrush(g));p.drawEllipse(pt,r,r)
        glow(QPointF(0,-scale*.12),scale*1.15,secondary,int(45*self.glow));glow(QPointF(0,0),scale*.85,primary,int(70*self.glow))
        # Project a connected mesh with slow depth oscillation and elastic breathing.
        pts=[]
        for i,(x,y,z,a) in enumerate(self.nodes):
            wave=math.sin(t*(1.1+energy)+a);angle=.16*math.sin(t*.45);xx=x*math.cos(angle)+z*math.sin(angle)+.018*wave;depth=z*math.cos(angle)-x*math.sin(angle);perspective=1+depth*.11;xx*=perspective;yy=(y+.018*math.cos(t*1.5+i))*perspective
            pts.append(QPointF(scale*xx,scale*yy))
        outline=pts[:self.outline_count];silhouette=QPainterPath((outline[-1]+outline[0])*.5)
        for i,pt in enumerate(outline):silhouette.quadTo(pt,(pt+outline[(i+1)%len(outline)])*.5)
        silhouette.closeSubpath();fill=QColor(primary);fill.setAlpha(25);p.setBrush(QBrush(fill));edge=QColor(primary);edge.setAlpha(95);p.setPen(QPen(edge,max(1.,scale*.009)));p.drawPath(silhouette)
        # Curved orbital filaments create volume while keeping the bounded node rig.
        for i in range(5):
            p.save();p.rotate(-30+i*24+4*math.sin(t*.5+i));orbit=QColor(accent if i%2 else secondary);orbit.setAlpha(55+int(self.glow*45));p.setPen(QPen(orbit,max(.6,scale*.007)));p.setBrush(Qt.BrushStyle.NoBrush);p.drawEllipse(QRectF(-scale*1.12,-scale*(.25+i*.035),scale*2.24,scale*(.5+i*.07)));p.restore()
        for i,j in self.edges:
            c=QColor(primary if (i+j)%3 else secondary);c.setAlpha(int(65+65*self.glow));p.setPen(QPen(c,max(.6,scale*.008)));curve=QPainterPath(pts[i]);mid=(pts[i]+pts[j])*.5;mid+=QPointF(scale*.018*math.sin(i+t),-scale*.025);curve.quadTo(mid,pts[j]);p.drawPath(curve)
        for i,pt in enumerate(pts):
            c=accent if i%5<3 else secondary if i%5==3 else QColor("#ffc45a");pulse=.65+.35*math.sin(t*(2+energy)+i*.7);r=max(1.4,scale*(.017+.011*pulse))
            if self.glow>.05:glow(pt,r*(2+2*self.glow),c,int(120*self.glow))
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(QBrush(c));p.drawEllipse(pt,r,r)
            p.setBrush(QColor("#ecfdff"));p.drawEllipse(pt,r*.36,r*.36)
        # Orbiting particles and two platform rings.
        for j in range(3):
            c=QColor(accent if j!=1 else secondary);c.setAlpha(int(90*self.glow));p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(c,1));p.drawEllipse(QRectF(-scale*(1.13+j*.07),scale*(.79+j*.045),scale*(2.26+j*.14),scale*.17))
        for i in range(4):
            a=t*(.7+i*.13)+i*math.pi/2;pt=QPointF(scale*1.16*math.cos(a),scale*.69*math.sin(a));glow(pt,scale*.065,secondary if i%2 else accent,150)
        # Face is procedural vector geometry, expressions controlled by the rig.
        blink=(max(0.,1-abs((t%4.7)-4.45)/.13))
        eye=max(.07,v["eye"]*(1-.93*blink))
        def line(path,width,color):
            c=QColor(color);c.setAlpha(int(75*self.glow));pen=QPen(c,width*2.7);pen.setCapStyle(Qt.PenCapStyle.RoundCap);p.setPen(pen);p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(path)
            pen=QPen(QColor("#e8fdff"),width);pen.setCapStyle(Qt.PenCapStyle.RoundCap);p.setPen(pen);p.drawPath(path)
        for x in ((-.33,.33) if self.avatar_shape=="Samoyedo" else ()):
            path=QPainterPath(QPointF((x-.13)*scale,.045*scale))
            if v["smile"]>.35 and eye<.8:path.quadTo(QPointF(x*scale,(-.20*eye-.02)*scale),QPointF((x+.13)*scale,.045*scale))
            else:path.cubicTo(QPointF((x-.13)*scale,(-.28*eye)*scale),QPointF((x+.13)*scale,(-.28*eye)*scale),QPointF((x+.13)*scale,.045*scale))
            line(path,max(2,scale*.04),primary)
        if self.avatar_shape in ("Alien","Visor"):
            p.save()
            p.setBrush(QColor('#050f1c'))
            p.setPen(QPen(primary,max(1.3,scale*.025)))
            if self.avatar_shape=="Alien":
                for sign in (-1,1):
                    p.save()
                    p.translate(sign*.43*scale,-scale*.06)
                    p.rotate(-sign*32)
                    p.drawEllipse(QPointF(0,0),scale*.35,max(.04,eye*.20)*scale)
                    p.setBrush(primary)
                    p.drawEllipse(QPointF(0,0),scale*.07,scale*.09*eye)
                    p.restore()
            else:
                p.drawRoundedRect(QRectF(-.8*scale,-.36*scale,1.6*scale,.64*scale),scale*.22,scale*.22)
                p.setPen(QPen(secondary,max(2.,scale*.07*eye)))
                p.drawLine(QPointF(-.61*scale,-.05*scale),QPointF(.61*scale,-.05*scale))
            p.restore()
        nose=QPainterPath(QPointF(-.09*scale,.145*scale));nose.quadTo(QPointF(0,.09*scale),QPointF(.09*scale,.145*scale));nose.quadTo(QPointF(.04*scale,.23*scale),QPointF(0,.23*scale));nose.quadTo(QPointF(-.04*scale,.23*scale),QPointF(-.09*scale,.145*scale));nose.closeSubpath()
        if self.avatar_shape=="Samoyedo":
            p.setPen(QPen(primary,max(1.5,scale*.013)));p.setBrush(QBrush(QColor('#0a1728')));p.drawPath(nose)
        mouth=QPainterPath(QPointF(-.115*scale,.29*scale))
        openness=max(v["mouth"]*.11,self.level*.21 if self.state=="Hablando" else 0.)
        mouth.quadTo(QPointF(0,(.29+.17*v["smile"]+openness)*scale),QPointF(.115*scale,.29*scale))
        line(mouth,max(1.8,scale*.035),primary)
        if self.show_state:p.resetTransform();p.setPen(primary);p.drawText(QRectF(0,h-26,w,24),Qt.AlignmentFlag.AlignCenter,self.state)

