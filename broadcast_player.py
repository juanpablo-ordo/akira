"""A user-launched, isolated player. Only the approved public video can be sampled."""
import base64
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from live_markets import current

# Isolated JS world. No access to the user's browser session, account, microphone,
# OS input, desktop, other tabs or files. Never capture ads or protected media.
SCRIPT=r"""
(()=>{
 const video=document.querySelector('video.html5-main-video')
 const active=()=>video && !video.mediaKeys && video.isConnected &&
   !document.querySelector('.ad-showing,.ad-interrupting') &&
   location.origin==='https://www.youtube.com' && location.pathname==='/watch' &&
   new URL(location.href).searchParams.get('v')==='VIDEO_ID'
 const state=globalThis.akiraCapture
 if(state){
   if(!active() || state.video!==video || state.source!==video.currentSrc) return 'changed'
   return state.clip || state.phase
 }
 if(!active() || video.readyState<2) return 'waiting'
 if(video.paused){video.play().catch(()=>{});return 'waiting'}
 if(!video.captureStream || !window.MediaRecorder)return 'unsupported'
 try{
   const input=video.captureStream()
   if(!input.getAudioTracks().length || !input.getVideoTracks().length){
     input.getTracks().forEach(t=>t.stop())
     return 'unsupported'
   }
   const s=globalThis.akiraCapture={phase:'collecting',video,source:video.currentSrc}
   const frame=document.createElement('canvas')
   frame.width=640;frame.height=360
   const ctx=frame.getContext('2d')
   ctx.drawImage(video,0,0,640,360)
   const scaled=frame.captureStream(4)
   scaled.addTrack(input.getAudioTracks()[0])
   const rec=new MediaRecorder(scaled,{mimeType:'video/webm;codecs=vp8,opus',videoBitsPerSecond:750000,audioBitsPerSecond:48000})
   let chunks=[],total=0
   const start=video.currentTime
   rec.ondataavailable=e=>{total+=e.data.size;if(total<=8000000)chunks.push(e.data)}
   rec.onerror=()=>s.phase='unsupported'
   const guard=setInterval(()=>{
     if(active())ctx.drawImage(video,0,0,640,360)
     if(!active() || s.source!==video.currentSrc || total>8000000){s.phase='changed';clearInterval(guard);if(rec.state==='recording')rec.stop()}
   },200)
   rec.onstop=()=>{
     clearInterval(guard)
     scaled.getTracks().forEach(t=>t.stop())
     input.getTracks().forEach(t=>t.stop())
     if(!active()||s.phase!=='collecting'||total<1024||total>8000000||video.currentTime-start<9){
        s.phase='changed';return
     }
     const reader=new FileReader()
     reader.onload=()=>{s.clip=reader.result}
     reader.readAsDataURL(new Blob(chunks,{type:'video/webm'}))
   }
   rec.start(1000)
   setTimeout(()=>{if(rec.state==='recording')rec.stop()},12000)
   return 'collecting'
 }catch{return 'unsupported'}
})()
"""

def decode_clip(value):
    prefix='data:video/webm;base64,'
    if not value.startswith(prefix) or len(value)>10666700:raise ValueError('Formato de muestra no admitido')
    raw=base64.b64decode(value[len(prefix):],validate=True)
    if not 1024<=len(raw)<=8000000 or not raw.startswith(b'\x1aE\xdf\xa3'):raise ValueError('Muestra no válida')
    return raw

def analyze(row,root,settings,event,clip,observed):
    from media_review import sample
    def check():
        if event.is_set() or not 0<=time.time()-observed<90:raise InterruptedError()
    check()
    with TemporaryDirectory(prefix='akira_player_') as folder:
        path=Path(folder)/'watch.webm'
        path.write_bytes(decode_clip(clip))
        result=sample(path,12,path.parent,root,dict(settings,background_clip=True),check)
        check()
        return dict(result,name=row['name'],url=row['url'],observed=observed)

def launch(panel,row,event,complete,*,screen=None):
    """All browser objects live on the Qt thread, only for this one request."""
    from PySide6.QtCore import QTimer,QUrl,Qt
    from PySide6.QtWidgets import QWidget,QDialog,QVBoxLayout,QLabel,QPushButton
    from PySide6.QtWebEngineCore import QWebEnginePage,QWebEngineProfile,QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
    if not current(row,time.time()) or event.is_set():raise ValueError('Directo vencido')
    class Page(QWebEnginePage):
        def acceptNavigationRequest(self,url,kind,main):
            return not main or url.toString()==row['url']
        def createWindow(self,kind):return None
        def chooseFiles(self,*args):return []
    dlg=QDialog(panel) if screen is None else QWidget(screen)
    dlg.setWindowTitle('Akira · '+row['name']+' · permiso único')
    if screen is None:dlg.resize(890,600)
    box=QVBoxLayout(dlg)
    note=QLabel()
    box.addWidget(note)
    profile=QWebEngineProfile(dlg)
    profile.downloadRequested.connect(lambda item:item.cancel())
    player=QWebEngineView(dlg)
    player.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
    if screen is not None:
        box.setContentsMargins(0,0,0,0)
        box.setSpacing(0)
        note.hide()
        loading=QLabel('YouTube · conectando…',dlg)
        loading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        loading.setStyleSheet('background:#0a1825;color:#8ee5db;font-size:12px')
        loading.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        player.setZoomFactor(.3)
        player.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        player.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    page=Page(profile,player)
    player.setPage(page)
    if screen is not None:page.setAudioMuted(True)
    page.permissionRequested.connect(lambda request:request.deny())
    for attr in ('JavascriptCanOpenWindows','LocalContentCanAccessFileUrls','PlaybackRequiresUserGesture','ScreenCaptureEnabled','AllowRunningInsecureContent','FullScreenSupportEnabled','WebGLEnabled'):
        page.settings().setAttribute(getattr(QWebEngineSettings.WebAttribute,attr),False)
    box.addWidget(player,1)
    stop=QPushButton('DETENER Y DESCARTAR')
    if screen is None:stop.clicked.connect(dlg.reject)
    else:stop.hide()
    box.addWidget(stop)
    timer=QTimer(dlg)
    started=time.monotonic()
    deadline=started+(90 if screen is None else 38)
    script=SCRIPT.replace('VIDEO_ID',row['url'].split('=')[-1])
    state={'closed':False,'pending':False,'phase':'waiting'}
    def finish(clip='',error=''):
        if state['closed']:return
        state['closed']=True
        timer.stop()
        player.stop()
        page.setAudioMuted(True)
        dlg.hide()
        if screen is not None:screen.removeWidget(dlg)
        # Destroy the page before its off-the-record profile.
        player.destroyed.connect(dlg.deleteLater)
        player.deleteLater()
        complete(clip,error)
    def response(value):
        if state['closed']:return
        state['pending']=False
        if event.is_set() or time.monotonic()>=deadline or page.url().toString()!=row['url']:
            finish(error='Permiso terminado.');return
        if not isinstance(value,str):return
        if value.startswith('data:'):
            finish(value);return
        if value in ('changed','unsupported'):
            finish(error='No se pudo tomar la muestra en esta ventana. Puedes elegir Compartir pestaña.');return
        if screen is not None and value=='collecting':
            loading.hide()
            screen.setToolTip('Recibiendo 12 s de vídeo y audio del reproductor')
        state['phase']=value
    def tick():
        if state['closed']:return
        left=deadline-time.monotonic()
        if event.is_set() or left<=0 or not current(row,time.time()):
            finish(error='Terminó el permiso o venció el directo.');return
        note.setText(('Tomando 12 s de audio e imagen' if state['phase']=='collecting' else
            'Buscando el reproductor público. Si YouTube requiere interacción, puedes detener la sesión.')+f'  ·  {int(left)} s restantes')
        if screen is not None and state['phase']=='waiting' and time.monotonic()-started>14:
            finish(error='El reproductor no arrancó. Siguen las noticias y los datos de mercado.')
            return
        if state['pending'] or page.url().toString()!=row['url']:return
        state['pending']=True
        page.runJavaScript(script,1,response)
    if screen is None:dlg.finished.connect(lambda *_:finish(error='Sesión detenida.'))
    else:
        screen.addWidget(dlg)
        screen.setCurrentWidget(dlg)
        dlg.cancel_capture=lambda:finish(error='Muestra detenida.')
    def loaded(ok):
        if not ok and not state['closed']:
            finish(error='YouTube no respondió. Puedes probar Compartir pestaña.')
    player.loadFinished.connect(loaded)
    timer.timeout.connect(tick)
    dlg.show()
    if screen is not None:
        loading.setGeometry(dlg.rect())
        loading.raise_()
        def progress(value):
            if state['closed'] or state['phase']=='collecting':return
            loading.setGeometry(dlg.rect())
            loading.setText(f'YouTube · {value} %' if value<100 else 'Esperando vídeo y audio…')
            screen.setToolTip(loading.text())
        player.loadProgress.connect(progress)
    player.load(QUrl(row['url']))
    timer.start(500)
    return dlg
