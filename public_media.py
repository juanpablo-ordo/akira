"""Public media is sampled off the MT5 and UI threads. No chat turns or browser sessions."""
from collections import defaultdict
from threading import Lock
import re
import time

from live_markets import current, classify, inspect_live, BY_NAME
from media_review import video_url
from youtube_support import classify_error

_GATE=Lock()
PAUSE={'RATE_LIMITED','AUTH_REQUIRED','ACCESS_DENIED','MISSING_RUNTIME','CERTIFICATE_ERROR'}

def failure(error):
    message=str(error).lower()
    if 'format is not available' in message or 'no video formats' in message:
        return 'FORMAT','Sin formato de audio o vídeo público compatible.'
    code=classify_error(error)
    return code,{'RATE_LIMITED':'YouTube limitó las consultas. Reintento diferido.',
        'MISSING_RUNTIME':'Comprueba Deno y el componente de YouTube del instalador.',
        'CERTIFICATE_ERROR':'No se pudo verificar el certificado.',
        'AUTH_REQUIRED':'YouTube exige una sesión. El análisis público no usa tu cuenta.',
        'ACCESS_DENIED':'YouTube denegó la consulta pública.',
        'UNAVAILABLE':'Emisión retirada o privada.'}.get(code,'No se obtuvo una muestra reproducible. Se volverá a intentar.')

def next_item(sources,now):
    def data(key):return (sources.get(key) or {}).get('data') or {}
    previous=data('multimedia')
    if max(previous.get('pause',0),data('directos').get('pause',0))>now:return
    history={r['url']:r for r in previous.get('rows',[]) if r.get('url')}
    def due(row):
        item=history.get(row['url'],{})
        return item.get('retry',0)<=now
    live=[r for r in data('directos').get('rows',[]) if current(r,now) and due(r)]
    videos=[]
    for row in data('youtube').get('rows',[])[:12]:
        if row.get('complete') or row.get('caption_error') in PAUSE:continue
        try:url=video_url(row.get('url'))
        except ValueError:continue
        item=dict(url=url,name=str(row.get('title') or url)[:90],status='recorded')
        if due(item):videos.append(item)
    # Give archived material every fourth slot, with priority for fresh streams.
    pool=(videos if previous.get('turn',0)%4==3 and videos else live or videos)
    if pool:return min(pool,key=lambda r:history.get(r['url'],{}).get('observed',0))

def observations(item,body,observed):
    from strategy_adaptation import RULES
    terms=[key for key,rule in RULES.items() if any(re.search(r'\b'+re.escape(t)+r'\b',body,re.I) for t in rule['terms'])]
    return dict(name=item['name'],url=item['url'],observed=observed,live=item.get('status')=='live',
                cues=classify(body) if item.get('status')=='live' else {},topics=terms,excerpt=' '.join(body.split())[:380])

def work(worker,item,previous):
    from local_inference import PRIORITY
    from media_review import inspect
    live=item.get('status')=='live'
    now=worker.clock
    if PRIORITY.users or not _GATE.acquire(False):
        return previous
    try:
        cfg=dict(worker.cfg['assistant'],background_clip=True,audio_only=bool(worker.pending_queue or worker.pending_future))
        try:
            result=(inspect_live(item,worker.root,cfg,worker.stop,lambda frame:None) if live else
                    inspect(item['url'],worker.root,cfg,worker.stop))
            if worker.stop.is_set() or not worker.source_enabled('directos'):return previous
            body=result.get('body','').strip()
            row=observations(item,body,now())
            row.update(code='SAMPLE' if body else 'NO_CONTENT',audio=result.get('audio_samples',0),
                       frames=result.get('frames_analyzed',0),detail=result.get('note','')[:350],
                       retry=now()+(150 if live and body else 600 if live else 86400))
        except InterruptedError:return previous
        except Exception as exc:
            code,detail=failure(exc)
            row=dict(name=item['name'],url=item['url'],live=live,code=code,observed=now(),
                     detail=detail,retry=now()+(900 if code in PAUSE else 360))
        history=[r for r in previous.get('rows',[]) if r.get('url')!=row['url'] and 0<=now()-r.get('observed',0)<86400]
        if row['code']=='SAMPLE' and live:
            try:
                with worker.lock:manual=list(worker.live_samples.values())
                row['proposed']=worker.strategy_lab.adaptation.ingest_broadcasts([row]+history+manual)
            except Exception:row['detail']+=' No se registró el estudio.'
        return dict(rows=[row]+history[:23],turn=previous.get('turn',0)+1,
                    pause=now()+900 if row['code'] in PAUSE else 0,
                    detail=row['name']+' · '+row['code']+' · '+row['detail'])
    finally:_GATE.release()

def themes(samples,now):
    # Keep partial sources separate from fully transcribed educational material.
    counts=defaultdict(set)
    for r in samples:
        if r.get('live') and r.get('name') in BY_NAME and 0<=now-r.get('observed',0)<600:
            for key in r.get('topics',[]):counts[key].add(r['name'])
    return {k:sorted(v) for k,v in counts.items()}

def summary(data):
    lines=[]
    for row in (data or {}).get('rows',[])[:16]:
        stamp=time.strftime('%H:%M:%S',time.localtime(row.get('observed',0)))
        lines.append(stamp+'   '+row['name']+'   ·   '+row['code'])
        if row.get('code')=='SAMPLE':
            lines.append(f"{row['audio']} fragmentos con voz · {row['frames']} imágenes · "+(', '.join(row['topics']) or 'sin patrón reconocido'))
            lines.append(row['excerpt'])
        lines.append(row['detail']+'\n')
    return '\n'.join(lines) or 'Esperando una emisión o un vídeo público sin transcripción.'
