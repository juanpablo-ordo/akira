"""Deterministic, labelled visual fixture used only by --self-check --capture-ui."""
import math,time
from akira.market import Bar
from akira.performance import summarize


def apply(window):
    now=time.time();span=3600;closed=int(now//span)*span;symbols={}
    for symbol,target in (('BTCUSDm',76842.60),('XAUUSDm',2657.40)):
        scale=target*.006;bars=[]
        for i in range(110):
            close=target+scale*(math.sin(i*.22)+i*.019-1.8);opened=close-scale*.20*math.cos(i*.9)
            bars.append(Bar(closed-(110-i)*span,opened,max(opened,close)+scale*.24,min(opened,close)-scale*.25,close,100+abs(math.sin(i*.72))*230))
        symbols[symbol]={'bid':target,'ask':target+target*.0001,'frame':'H1','tick_time':now,'bars':bars,'digits':2}
    window.pause.setChecked(True);window.mt5_connected=False
    window.snapshot={'time':now,'account_id':[0,'Validación visual','DEMO'],'account_mode':'DEMO','currency':'USD','balance':1000.,'equity':1012.40,'margin_free':994.,'margin':18.40,'symbols':symbols,'positions':[],'orders':[]}
    window.day_net_text='+32.70 USD';window.day_scope=tuple(window.snapshot['account_id']);window.render();window.render_account()
    for i,text in enumerate(('Consultando fuentes públicas','Revisando liquidez','Analizando estructura M15','Analizando estructura M30','Analizando estructura H1','Analizando estructura H4','Comparando compras y ventas','Validando riesgo y costes','Preparando candidatas')):
        window.activity_rows.append((f'12:34:{10+i:02d}','Fuentes' if i<2 else 'Análisis' if i<7 else 'Inteligencia','PRUEBA VISUAL · '+text))
    window.refresh_activity_view()
    rows=[]
    for i,net in enumerate((4,-2,8,-3,7,9,-1,6,3,10,-5,6,8,2)):
        rows.append({'time':now-(14-i)*86400,'ticket':i,'symbol':'BTCUSDm','volume':.01,'net':net,'profit':net+.1,'commission':-.1,'swap':0,'fee':0})
    window.financial={'rows':rows,'currency':'USD','summary':summarize(rows)};window.reference_controller.tick()
    window.page_subtitle.setText('VALIDACIÓN VISUAL · DATOS SIMULADOS · SIN CONEXIÓN NI ENVÍO DE ÓRDENES')
    window.status.setText('DATOS SIMULADOS · prueba aislada de composición');window.connection_badge.setText('MT5: SIN CONECTAR')
