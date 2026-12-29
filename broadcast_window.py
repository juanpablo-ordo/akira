"""Single-use, user-approved public broadcast in a dedicated local browser page."""
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
import secrets
import time
import webbrowser
from tempfile import TemporaryDirectory
from live_markets import current
from media_review import sample

PAGE="""<!doctype html><html lang="es"><meta charset="utf-8">
<title>AKIRA • Emisión temporal</title>
<style>body{margin:4vh auto;width:90vw;background:#051327;color:#e1f5ff;font:18px system-ui}
strong{letter-spacing:4px;color:#40e6ff} main{max-width:1150px;aspect-ratio:16/9}
iframe{width:100%;height:100%;border:0} button{background:#44e6ce;font:inherit;border:none;
padding:12px 22px;border-radius:22px;margin:8px}#stop{background:#ffc4b5}</style>
<strong>AKIRA &nbsp; / &nbsp; YOUTUBE</strong>
<p id="msg">Inicia el vídeo. Comparte solo esta pestaña con su audio durante 12 segundos.</p>
<main id="surface"><iframe allow="autoplay; encrypted-media" referrerpolicy="strict-origin-when-cross-origin"
src="https://www.youtube-nocookie.com/embed/VIDEO_ID?autoplay=1"></iframe></main>
<button id="share">Compartir esta pestaña</button><button id="stop">Detener y cerrar</button>
<script>
const text=document.querySelector('#msg'), share=document.querySelector('#share'), player=document.querySelector('main')
let stream, revoked=false,rec
function finish(note){
 revoked=true
 if(stream) stream.getTracks().forEach(t=>t.stop())
 player.replaceChildren()
 share.disabled=true
 text.textContent=note
 clearInterval(pulse)
}
const pulse=setInterval(async()=>{try{if(!(await fetch(location.pathname+'active')).ok)throw Error()}
catch{finish('Sesión terminada. Puedes cerrar esta pestaña.')}},1000)
document.querySelector('#stop').onclick=()=>{finish('Cancelado');navigator.sendBeacon(location.pathname+'end','');window.close()}
window.addEventListener('pagehide',()=>{if(!revoked)navigator.sendBeacon(location.pathname+'end','');finish('Fin')})
setTimeout(()=>finish('Permiso vencido'),89000)
share.onclick=async()=>{
 share.disabled=true
 try{
  if(!window.CropTarget)throw Error()
  stream=await navigator.mediaDevices.getDisplayMedia({video:{displaySurface:'browser',frameRate:4},audio:true,
    preferCurrentTab:true,selfBrowserSurface:'include',surfaceSwitching:'exclude',monitorTypeSurfaces:'exclude',systemAudio:'exclude'})
  const track=stream.getVideoTracks()[0]
  if(revoked||track.getSettings().displaySurface!=='browser'||!stream.getAudioTracks().length)throw Error()
  await track.cropTo(await CropTarget.fromElement(player))
  if(revoked)throw Error()
  const pieces=[]
  rec=new MediaRecorder(stream,{mimeType:'video/webm;codecs=vp8,opus',videoBitsPerSecond:750000})
  rec.ondataavailable=e=>pieces.push(e.data)
  let complete=false
  rec.onstop=async()=>{
    if(!complete||revoked){finish('Se interrumpió la muestra.');return}
    finish('Analizando en Akira. Puedes cerrar la pestaña.')
    try{if(!(await fetch(location.pathname+'clip',{method:'POST',body:new Blob(pieces,{type:'video/webm'})})).ok)throw Error()}
    catch{text.textContent='No se recibió el fragmento. Vuelve a intentarlo en Akira.'}
  }
  rec.start()
  text.textContent='Analizando la emisión durante 12 segundos. Puedes detenerla en cualquier momento.'
  setTimeout(()=>{if(!revoked&&rec.state==='recording'){complete=true;rec.stop()}},12000)
 }catch{finish('Necesito esta pestaña con audio en Chrome o Edge compatibles. No se guardó la muestra.')}
}
</script></html>"""

def watch(row,root,settings,cancel,open_page=webbrowser.open_new):
    if not current(row,time.time()):raise ValueError('Emisión vencida')
    page=PAGE.replace('VIDEO_ID',row['url'].split('=')[-1]).encode()
    key='/'+secrets.token_urlsafe(32)+'/'
    until=time.monotonic()+90
    clips=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*_):pass
        def setup(self):
            super().setup()
            self.connection.settimeout(3)
        def allowed(self):
            return self.headers.get('Host')==host and not cancel.is_set() and time.monotonic()<until
        def reply(self,body=b'',code=200):
            self.send_response(code)
            self.send_header('Content-Type','text/html; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Frame-Options','DENY')
            self.send_header('Referrer-Policy','strict-origin')
            self.end_headers()
            self.wfile.write(body)
        def do_GET(self):
            if not self.allowed() or self.path not in (key,key+'active'):return self.reply(code=404)
            self.reply(page if self.path==key else b'')
        def do_POST(self):
            if not self.allowed() or self.headers.get('Origin')!='http://'+host:return self.reply(code=403)
            if self.path==key+'end':
                cancel.set()
                return self.reply()
            length=self.headers.get('Content-Length','')
            if (self.path!=key+'clip' or self.headers.get('Content-Type')!='video/webm' or
                    not length.isdecimal() or len(length)>8 or not 0<int(length)<=8000000):return self.reply(code=400)
            data=self.rfile.read(int(length))
            if len(data)!=int(length) or not data.startswith(b'\x1aE\xdf\xa3') or not self.allowed():return self.reply(code=400)
            clips.append(data)
            self.reply()
    with HTTPServer(('127.0.0.1',0),Handler) as server:
        server.timeout=.25
        host='127.0.0.1:'+str(server.server_port)
        if not open_page('http://'+host+key):raise RuntimeError('No se abrió el navegador')
        while not clips and not cancel.is_set() and time.monotonic()<until:server.handle_request()
    if not clips or cancel.is_set():raise InterruptedError()
    def check():
        if cancel.is_set() or time.monotonic()>until+90:raise InterruptedError()
    with TemporaryDirectory(prefix='akira_tab_') as d:
        folder=Path(d)
        clip=folder/'live.webm'
        clip.write_bytes(clips.pop())
        result=sample(clip,12,folder,root,dict(settings,background_clip=True),check)
        return dict(result,name=row['name'],url=row['url'],observed=time.time())
