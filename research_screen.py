"""Home preview of public work. This widget has no trading or OS input API."""
import html
import threading
import time
from urllib.parse import urlsplit
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame,QHBoxLayout,QVBoxLayout,QLabel,QStackedWidget,QSizePolicy
from studio_widgets import button
from live_markets import current
from live_panel import enabled,open_panel

def clean(value):
    return ' '.join(str(value or '').split())[:240]

def activity(research,now):
    rows=[]
    names={'directos':'YouTube · emisiones','multimedia':'YouTube · audio e imagen',
           'youtube':'YouTube · subtítulos','news':'Noticias','fed':'Reserva Federal',
           'daily':'Contexto diario','technical':'Análisis técnico','search':'Búsqueda',
           'global_news':'Prensa','calendar':'Calendario','derivatives':'Derivados',
           'venue':'Mercado','event_news':'Actualidad','strategy_reference':'Estrategias'}
    for key,r in (research.get('sources') or {}).items():
        prefix,_,topic=key.partition(':')
        if not r.get('enabled',True) or prefix not in names:continue
        name=names[prefix]+(' · '+clean(topic) if topic else '')
        running=r.get('inflight')
        stamp=r.get('last_attempt') if running or r.get('error') else r.get('updated')
        if not isinstance(stamp,(float,int)) or not 0<=now-stamp<1800:continue
        phase='Consultando' if running else 'Sin respuesta' if r.get('error') else 'Recibido' if r.get('usable') else 'Sin datos útiles'
        rows.append((bool(running),stamp,name,phase))
    return sorted(rows,reverse=True)

def web_story(research,index):
    stories=[item for item in research.get('news',[]) if isinstance(item,dict) and item.get('title')]
    if not stories:return '',''
    item=stories[index%len(stories)]
    try:host=urlsplit(str(item.get('url') or item.get('link') or '')).hostname
    except ValueError:host=None
    return clean(host or item.get('source') or 'Prensa'),clean(item['title'])

def candidate(row,entry,now):
    return (current(row,now) and entry.get('url')==row['url'] and entry.get('name')==row['name']
            and entry.get('code') in ('FORMAT','NO_CONTENT','NETWORK_ERROR')
            and 0<=now-entry.get('observed',0)<600)

class ResearchScreen(QFrame):
    def __init__(self,w):
        super().__init__()
        self.w=w
        self.session=None
        self.player=None
        self.attempts={}
        self.failures=0
        self.retry_after=0
        self.last_story=None
        self.due=self.paint_due=self.note_until=0
        self.note=''
        self.last_image=None
        self.setObjectName('researchScreen')
        self.setStyleSheet('QFrame#researchScreen{background:#081c2e;border:1px solid #18536a;border-radius:12px;}')
        row=QHBoxLayout(self)
        row.setContentsMargins(10,8,12,8)
        row.setSpacing(14)
        self.screen=QStackedWidget()
        self.screen.setFixedSize(224,126)
        row.addWidget(self.screen)
        self.image=QLabel()
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image.setWordWrap(True)
        self.image.setTextFormat(Qt.TextFormat.PlainText)
        self.image.setStyleSheet('color:#78e4ec;background:#03121f;border:1px solid #16425b;border-radius:8px;font-size:14px;padding:4px')
        self.screen.addWidget(self.image)
        self.reader=QLabel()
        self.reader.setWordWrap(True)
        self.reader.setTextFormat(Qt.TextFormat.RichText)
        self.reader.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.reader.setStyleSheet('background:#03121f;border:1px solid #16425b;border-radius:8px;padding:6px;color:#def2ff;font-size:13px')
        self.screen.addWidget(self.reader)
        body=QVBoxLayout()
        row.addLayout(body,1)
        self.lines=[]
        for color,size in [('#4fdfcc',13),('#edf9ff',17),('#bfd1e2',14),('#8eb6d6',13),('#80e7fe',13)]:
            line=QLabel()
            line.setTextFormat(Qt.TextFormat.PlainText)
            line.setStyleSheet(f'color:{color};font-size:{size}px')
            line.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
            body.addWidget(line)
            self.lines.append(line)
        tools=QVBoxLayout()
        row.addLayout(tools)
        for key,caption,fn in [('video','Pausar visor',self.toggle),('list','Directos',lambda:open_panel(w)),('web','Fuentes',lambda:w.navigate(4)),('why','Decisiones',self.history)]:
            btn=button(w.text(caption),fn)
            if key!='video':w.tr.bind(btn,caption)
            btn.setProperty('new_key','monitor-'+key)
            tools.addWidget(btn)
            if key=='video':self.toggle_btn=btn
        self.toggle_btn.setToolTip('Pausa la reproducción automática del visor. La investigación de fondo continúa.')
        self.paused=False
        self.draw({},time.time())

    def history(self):
        from decision_trace import describe
        _,box=self.w.dialog_text('Decisiones recientes','')
        box.setPlainText(describe(self.w.controller.view,self.w.private))
        box.setOpenExternalLinks(False)

    def hideEvent(self,event):
        if self.player:self.halt()
        super().hideEvent(event)

    def toggle(self):
        self.paused=not self.paused
        if self.paused:self.halt()
        else:
            self.retry_after=self.due=self.failures=0
            self.attempts={k:v for k,v in self.attempts.items() if v=='done'}
        self.toggle_btn.setText(self.w.text('Activar visor' if self.paused else 'Pausar visor'))
        self.paint_due=0
        self.draw(self.w.controller.view,time.time())

    def halt(self):
        if self.session:
            self.session[0].set()
            self.attempts[self.session[2]]='stopped'
        self.session=None
        if self.player:
            player,self.player=self.player,None
            player.cancel_capture()
        self.screen.setCurrentWidget(self.image)

    def handles(self,row,entry):
        key=(row['url'],entry.get('observed'))
        return bool(self.session or self.attempts.get(key) in ('reading','done') or
                    (not self.paused and key not in self.attempts and candidate(row,entry,time.time())))

    def follow(self,view):
        now=time.time()
        w=self.w
        visible=w.page_index==0 and self.isVisible() and not w.isMinimized()
        allowed=(view.get('connected') and not w.controller.preview and enabled(w) and
                 not self.paused and not getattr(w,'_live_cancel',None))
        research=view.get('research') or {}
        live=[r for r in (research.get('directos') or {}).get('rows',[]) if current(r,now)]
        if self.session and (not allowed or not any(r['url']==self.session[1]['url'] for r in live)):
            self.halt()
        if not visible:
            if self.player:self.halt()
            return
        if now<self.paint_due:return
        self.paint_due=now+(1.5 if w._saving_ui else .75)
        self.attempts={k:v for k,v in self.attempts.items() if 0<=now-k[1]<600}
        reviews=(research.get('pending_reviews') or {}).values()
        busy=any(r.get('state') in ('QUEUED','RUNNING') for r in reviews)
        busy=busy or w.controller.chat_busy
        if busy and self.player:self.halt()
        # Never spawn a Chromium process behind the user's work or retry
        # a rejected stream continuously. The public worker keeps polling.
        if allowed and not self.session and now>=max(self.due,self.retry_after) and not busy:
            history=(research.get('multimedia') or {}).get('rows',[])
            for r in live:
                entry=next((e for e in history if e.get('url')==r['url']),{})
                key=(r['url'],entry.get('observed'))
                if key not in self.attempts and candidate(r,entry,now):
                    self.start(dict(r),key)
                    break
        if w.page_index==0:self.draw(view,now)

    def start(self,row,key):
        from broadcast_player import launch,analyze
        event=threading.Event()
        self.session=(event,row,key)
        self.attempts[key]='reading'
        self.due=time.time()+60
        c=self.w.controller
        settings=dict(c.cfg['assistant'])
        def receive(clip,error):
            if event.is_set():return
            self.player=None
            self.screen.setCurrentWidget(self.image)
            stamp=time.time()
            def study():
                try:return dict(analyze(row,c.folder,settings,event,clip,stamp),key=key)
                except Exception:return dict(key=key,error='No se pudo interpretar la muestra')
            if error or not clip or not c.job('monitor_sample',study,'monitor_result'):
                self.accept(dict(key=key,error=error or 'Muestra no disponible'))
        try:self.player=launch(self,row,event,receive,screen=self.screen)
        except Exception:receive('','Reproductor no disponible')

    def accept(self,data):
        if not self.session or self.session[2]!=data.get('key'):return
        event,row,key=self.session
        self.session=None
        c=self.w.controller
        body=clean(data.get('body'))
        ok=bool(body and not event.is_set() and enabled(self.w) and current(row,time.time()) and
                c.request(dict(action='live_sample',name=row['name'],url=row['url'],
                               observed=data['observed'],body=data['body'][:4000])))
        self.attempts[key]='done' if ok else 'failed'
        self.failures=0 if ok else self.failures+1
        if self.failures>=2:self.retry_after=time.time()+900
        self.note=row['name']+' · '+('Muestra enviada a revisión' if ok else data.get('error') or 'Sin contenido interpretable')
        self.note_until=time.time()+25
        self.paint_due=0

    def draw(self,view,now):
        research=view.get('research') or {}
        rows=activity(research,now)
        cursor=int(now//5)
        running=[r for r in rows if r[0]]
        host,title=web_story(research,cursor)
        target,frame=self.w.controller.monitor
        if not isinstance(target,dict):target=None
        if not (isinstance(frame,tuple) and len(frame)==4 and isinstance(frame[2],(float,int)) and
                isinstance(frame[3],(bytes,tuple))):frame=None
        images=()
        if frame and 0<=now-frame[2]<150:
            images=(frame[3],) if isinstance(frame[3],bytes) else frame[3][:6]
            if not all(isinstance(img,bytes) and 0<len(img)<180000 for img in images):images=()
        if target and frame and target.get('url')!=frame[0]:images=()
        show_frame=bool(images and (not title or now-frame[2]<15 or cursor%3==0))
        live=[r for r in (research.get('directos') or {}).get('rows',[]) if current(r,now)]
        last=next(iter((research.get('multimedia') or {}).get('rows',[])),{})
        head='INVESTIGACIÓN   /   '+str(len(running))+' consultas en curso   ·   '+str(len(live))+' directos detectados'
        text='Esperando consultas públicas' if view.get('connected') else 'Esperando conexión con MT5'
        caption='AKIRA   /   WEB'
        detail=''
        if rows:
            _,stamp,name,phase=(running or rows)[cursor%len(running or rows)]
            text=phase+' · '+name+' · hace '+str(int(now-stamp))+' s'
            caption=name+'\n'+phase
        if title:detail=host+'   /   '+title
        note='Al recibir una muestra se comprobarán voz e imagen.'
        if last:note=clean(last.get('name'))+' · '+clean(last.get('detail') or last.get('code'))
        if now<self.note_until:note=self.note
        elif now<self.retry_after:note='YouTube sin reproducción · reintento en '+str(int(self.retry_after-now))+' s · siguen las fuentes públicas'
        elif last.get('code') in ('AUTH_REQUIRED','ACCESS_DENIED','FORMAT','RATE_LIMITED'):
            note=clean(last.get('name'))+' · sin muestra · '+clean(last.get('detail') or last['code'])
        if self.session:
            text='YouTube   /   '+self.session[1]['name']
            note='Reproductor aislado · buscando una muestra pública' if self.player else 'Procesando audio e imagen en segundo plano'
        elif target:
            text=('Directo' if target.get('status')=='live' else 'Grabación')+' · '+clean(target.get('name'))
            note='Consultando contenido público'
        elif live and not title:detail=live[0]['name']+' · '+clean(live[0].get('title'))
        if self.paused:caption='Visor en pausa'
        if not self.session and not self.paused and title and not show_frame:
            # Feed reader. Never navigate to HTML or load images supplied by a headline.
            if self.last_story!=(host,title):
                self.last_story=(host,title)
                self.reader.setText('<span style="color:#55e0cc">● &nbsp; '+html.escape(host[:26])+'</span><br><br>'+
                                html.escape(title[:85])+('…' if len(title)>85 else ''))
                self.reader.setToolTip(title)
            self.screen.setCurrentWidget(self.reader)
        elif not self.player:self.screen.setCurrentWidget(self.image)
        if show_frame and not self.paused and not self.session:
            index=min(len(images)-1,int((now-frame[2])//2))
            key=(frame[0],frame[2],index)
            if self.last_image!=key:
                pix=QPixmap()
                if pix.loadFromData(images[index],'JPEG'):
                    self.image.setPixmap(pix.scaled(212,114,Qt.AspectRatioMode.KeepAspectRatio))
                    self.last_image=key
                else:
                    self.image.setText('Imagen no disponible')
                    self.last_image=None
            if self.last_image==key:
                note=f'Muestra {index+1}/{len(images)} · {frame[1]} · hace {int(now-frame[2])} s'
            else:note='No se pudo mostrar la imagen de la muestra'
        else:
            self.last_image=None
            if self.image.text()!=caption or self.image.pixmap() and not self.image.pixmap().isNull():
                self.image.setText(caption)
        timing=[]
        for symbol,info in (view.get('symbols') or {}).items():
            m=info.get('planning') or {}
            if 0<=now-m.get('at',0)<5:
                timing.append(f"{symbol[:3]}   {m['count']} propuestas · {m['map_ms']:g} ms")
        latency='   /   '.join(timing) or 'Mapa de entradas · esperando cotización y velas vigentes'
        for label,value in zip(self.lines,[head,text,detail or 'Sin titulares recientes',note,latency]):
            if label.toolTip()!=value:label.setToolTip(value)
            visible=label.fontMetrics().elidedText(value,Qt.TextElideMode.ElideRight,max(130,label.width()-3))
            if visible!=label.text():label.setText(visible)
