"""Studio market renderer shared with the classic desktop."""
import time,math
from PySide6.QtCore import Qt,QPointF,QRectF
from PySide6.QtGui import QPainter,QColor,QPen
from PySide6.QtWidgets import QWidget
from .chart_series import series
from .chart_labels import axis_label
from .studio_palette import palette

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
        p=QPainter(self); self.draw(p)

    def draw(self,p):
        p.fillRect(self.rect(),QColor(self.palette_colors["bg"]))
        forming=getattr(self,'forming',None)
        bars=(self.bars+([forming] if forming is not None else []))[-self.visible_bars:]
        if not bars:
            p.setPen(QColor("#a8c7d8")); p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,self.empty_reason);return
        values=getattr(self,'overrides',None) or self.values
        overlays={k:[*v,None] for k,v in values.items()} if forming is not None else values
        if self.mode=="Volumen":overlays={"Volumen":[b.v for b in self.bars]}
        vals=[v for seq in overlays.values() for v in seq[-self.visible_bars:] if v is not None]
        if self.mode=="Precio":
            vals += [v for b in bars for v in (b.l,b.h)]
            vals += [v for _,v,_ in self.levels if isinstance(v,(int,float)) and math.isfinite(v) and v>0]
        if not vals:
            p.setPen(QColor(self.palette_colors["muted"]))
            p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,"MT5 devolvió "+str(len(bars))+" velas. El indicador aún necesita historial.")
            return
        low,high=min(vals),max(vals)
        if self.mode in ("rsi14","adx14_simple"):low,high=0,100
        elif self.mode in ("macd","Volumen","atr14"):low=min(low,0);high=max(high,0)
        show_time_axis=getattr(self,'show_time_axis',True)
        rng=max(high-low,1e-9);left=8;right=max(left+1,self.width()-getattr(self,'axis_width',max(85,p.fontMetrics().horizontalAdvance(axis_label(high,self.mode,self.digits))+12)));top=24;volume_height=min(76,int(self.height()*.17)) if self.mode=='Precio' else 0;bottom=max(top+1,self.height()-(30 if show_time_axis else 8)-volume_height)
        def y(v):return bottom-(v-low)/rng*(bottom-top)
        if self.mode=='Precio':
            for lo,hi,weight in getattr(self,'liquidity',()):
                if hi<low or lo>high:continue
                a,b=y(min(high,hi)),y(max(low,lo))
                color=QColor('#ffb637' if weight>=75 else '#19c6c0' if weight>=40 else '#658bff')
                color.setAlpha(round(17+weight*.76))
                p.fillRect(QRectF(left,a,right-left,max(1,b-a)),color)
                color.setAlpha(210)
                p.fillRect(QRectF(right-42*weight/100,a,42*weight/100,max(2,b-a)),color)
        step=max(1,(right-left)/len(bars))
        for frac in ((0,.5,1) if self.height()<140 else (0,.25,.5,.75,1)):
            p.setPen(QPen(QColor("#294459"),1));yy=top+(bottom-top)*frac;p.drawLine(QPointF(left,yy),QPointF(right,yy))
            p.setPen(QColor("#a8c7d8"));p.drawText(right+3,int(yy)+4,axis_label(high-frac*rng,self.mode,self.digits))
        if self.mode=="Precio":
            for i,b in enumerate(bars):
                x=left+step*(i+.5);color=QColor("#ffc548" if b is forming else self.palette_colors["green"] if b.c>=b.o else self.palette_colors["red"])
                p.setPen(QPen(color,1));p.drawLine(QPointF(x,y(b.h)),QPointF(x,y(b.l)))
                p.fillRect(QRectF(x-step*.32,min(y(b.o),y(b.c)),step*.64,max(1,abs(y(b.o)-y(b.c)))),color)
        colors=(self.palette_colors["accent"],self.palette_colors["secondary"],"#c29dff","#9ad7ce","#9ad7ce","#ff9cbb","#8ccf7e","#eb8b78")
        for n,(name,seq) in enumerate(overlays.items()):
            color=QColor(colors[n%len(colors)]);p.setPen(QPen(color,1.3));prev=None
            for i,v in enumerate(seq[-self.visible_bars:]):
                if v is None:prev=None;continue
                cur=QPointF(left+step*(i+.5),y(v))
                if self.mode=="Volumen":p.fillRect(QRectF(cur.x()-step*.3,cur.y(),step*.6,max(1,bottom-cur.y())),color)
                elif self.mode=='macd' and getattr(self,'overrides',None):
                    color=QColor(self.palette_colors['green'] if v>=0 else self.palette_colors['red'])
                    p.fillRect(QRectF(cur.x()-step*.3,min(y(0),cur.y()),step*.6,max(1,abs(y(0)-cur.y()))),color)
                elif prev is not None:p.drawLine(prev,cur)
                prev=cur
        if self.mode=="Precio":
            for label,value,color in self.levels:
                if low<=value<=high:
                    yy=y(value);pen=QPen(QColor(color),1);pen.setStyle(Qt.PenStyle.DashLine);p.setPen(pen);p.drawLine(QPointF(left,yy),QPointF(right,yy));p.drawText(left+3,int(yy)-2,label+' '+axis_label(value,'Precio',self.digits))
            volume_top=bottom+8;volume_bottom=self.height()-(27 if show_time_axis else 5);maximum=max([b.v for b in bars]+[1])
            for i,b in enumerate(bars):
                color=QColor(self.palette_colors['green'] if b.c>=b.o else self.palette_colors['red']);color.setAlpha(140);height=max(1,(volume_bottom-volume_top)*b.v/maximum)
                p.fillRect(QRectF(left+step*(i+.15),volume_bottom-height,step*.7,height),color)
            if isinstance(self.quote,(int,float)) and low<=self.quote<=high:
                color=QColor(self.palette_colors['green'] if 0<=time.time()-self.quote_time<=10 else self.palette_colors['muted']);yy=y(self.quote);pen=QPen(color,1);pen.setStyle(Qt.PenStyle.DashLine);p.setPen(pen);p.drawLine(QPointF(left,yy),QPointF(right,yy));p.fillRect(QRectF(right,yy-10,self.width()-right,21),color);p.setPen(QColor(self.palette_colors['bg']));p.drawText(right+3,int(yy)+5,axis_label(self.quote,'Precio',self.digits))
            labels={'ema21':'EMA 21','ema50':'EMA 50','sma20':'SMA 20','bollinger_upper':'Bollinger (20, 2)','vwap20':'VWAP 20','support20':'S/R automáticos'}
            labels.update({key:key for key in overlays if key.startswith(('EMA ','BB ','VWAP '))})
            if self.height()<180:labels={}
            if labels:p.fillRect(QRectF(left+2,top+3,225,min(190,len(labels)*19+10)),QColor(1,10,18,205))
            row=0
            for i,(key,seq) in enumerate(overlays.items()):
                if key not in labels:continue
                value=next((x for x in reversed(seq) if x is not None),None);yy=top+17+row*19;color=QColor(colors[i%len(colors)]);p.setPen(QPen(color,3));p.drawLine(left+7,yy-3,left+20,yy-3);p.setPen(QColor(self.palette_colors['text']));p.drawText(left+26,yy,labels[key]);p.setPen(color)
                if value is not None and key not in ('support20','bollinger_upper'):p.drawText(left+82,yy,axis_label(value,'Precio',self.digits))
                row+=1
        from datetime import datetime
        from zoneinfo import ZoneInfo
        p.setPen(QColor(self.palette_colors['muted']))
        for i in range(6 if show_time_axis else 0):
            index=round((len(bars)-1)*i/5);label=datetime.fromtimestamp(bars[index].opened,ZoneInfo(self.display_zone)).strftime('%d %b' if i%2==0 else '%H:%M');x=left+step*(index+.5);p.drawText(QRectF(max(left,min(right-60,x-30)),self.height()-24,60,22),Qt.AlignmentFlag.AlignCenter,label)
        title={'rsi14':'RSI 14 · Wilder','macd':'MACD · histograma 12/26/9','atr14':'ATR 14','adx14_simple':'ADX 14','volume_ratio':'Volumen relativo'}.get(self.mode,self.mode)
        # Studio's standalone MACD is a line; the classic adapter supplies its histogram.
        if self.mode=='macd' and not getattr(self,'overrides',None):title='MACD · línea 12/26'
        p.setPen(QColor("#c7e3f2"));p.drawText(left,15,title+" · "+self.frame+" · MT5"+(" · última vela en formación" if forming is not None else " · velas cerradas")+" · rueda: zoom")

