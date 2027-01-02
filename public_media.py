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
    if ('format is not available' in message or 'no video formats' in message) and classify_error(error) in ('UNAVAILABLE','NETWORK_ERROR'):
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
    for row in data('directos').get('rows',[]):
        if (row.get('status')!='recorded' or row.get('name') not in BY_NAME
            or not 0<=now-row.get('checked',0)<300):continue
        try:url=video_url(row.get('url'))
        except ValueError:continue
        if row.get('url')==url and due(row):videos.append(row)
    for row in data('youtube').get('rows',[])[:12]:
        if row.get('complete') or row.get('caption_error') in PAUSE:continue
        try:url=video_url(row.get('url'))
        except ValueError:continue
        item=dict(url=url,name=str(row.get('title') or url)[:90],status='recorded')
        if due(item):videos.append(item)
    # Give archived material every fourth slot, with priority for fresh streams.
    pool=(videos if previous.get('turn',0)%4==3 and videos else live or videos)
    if pool:return min(pool,key=lambda r:history.get(r['url'],{}).get('observed',0))

def asset_patterns(text):
    # Attribute each idea only to the instrument actually discussed. In a
    # single-asset fragment, subsequent sentences can refer back to it.
    from strategy_adaptation import RULES
    symbols={'BTC':r'\b(?:btc(?:usd[tm]?)?|bitcoin)\b|ビットコイン|बिटकॉइन',
             'XAU':r'\b(?:xau(?:usdm?)?|gold|oro)\b|金価格|ゴールド|सोना|सोने'}
    translations={'H1_ALIGNMENT':('トレンド','रुझान','ट्रेंड'),'VOLUME':('出来高','वॉल्यूम'),
        'ORDERLY_BREAKOUT':('ブレイクアウト','再テスト','ब्रेकआउट','रीटेस्ट'),
        'PULLBACK':('押し目','戻り売り','पुलबैक')}
    def assets(t):return [a for a,rx in symbols.items() if re.search(rx,t,re.I)]
    all_assets=assets(text)
    result={a:set() for a in all_assets}
    for line in re.split(r'[.!?。\n]',text):
        owners=all_assets if len(all_assets)==1 else assets(line)
        if len(owners)!=1 or re.search(r'\b(?:no|sin|not|avoid|false|fake|falsa|falso)\b|なし|नहीं',line,re.I):continue
        for key,rule in RULES.items():
            if (any(re.search(r'\b'+re.escape(t)+r'\b',line,re.I) for t in rule['terms'])
                    or any(t in line for t in translations.get(key,()))):
                result[owners[0]].add(key)
    return {a:sorted(v) for a,v in result.items() if v}

def confirmations(samples,now):
    groups=defaultdict(dict)
    for row in samples:
        if not (row.get('live') and row.get('name') in BY_NAME and row.get('url')
                and 0<=now-row.get('observed',0)<600 and row.get('code','SAMPLE')=='SAMPLE'):continue
        for asset,topics in row.get('patterns',{}).items():
            for topic in topics:
                groups[(asset,topic)][row['url']]=row
    return {k:list(rows.values()) for k,rows in groups.items() if len({r['name'] for r in rows.values()})>=2}

def observations(item,body,observed):
    from strategy_adaptation import RULES
    terms=[key for key,rule in RULES.items() if any(re.search(r'\b'+re.escape(t)+r'\b',body,re.I) for t in rule['terms'])]
    patterns=asset_patterns(body[:4000])
    terms=sorted(set(terms).union(*patterns.values()))
    return dict(name=item['name'],url=item['url'],observed=observed,live=item.get('status')=='live',
                patterns=patterns,cues=classify(body) if item.get('status')=='live' else {},topics=terms,excerpt=' '.join(body.split())[:380])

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
            worker.media_target=dict(item)
            def frame(jpeg):
                if jpeg.startswith(b'\xff\xd8') and len(jpeg)<180000:
                    worker.media_preview=(item['url'],item['name'],now(),jpeg)
            def sequence(images):
                if images and not worker.stop.is_set():
                    worker.media_preview=(item['url'],item['name'],now(),tuple(images[:6]))
            frame.sequence=sequence
            result=(inspect_live(item,worker.root,cfg,worker.stop,frame) if live else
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
                    pause=now()+900 if row['code'] in ('RATE_LIMITED','MISSING_RUNTIME','CERTIFICATE_ERROR') else 0,
                    detail=row['name']+' · '+row['code']+' · '+row['detail'])
    finally:
        worker.media_target=None
        _GATE.release()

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
            for asset,keys in row.get('patterns',{}).items():
                lines.append(asset+' · patrones detectados · '+', '.join(keys))
            if row.get('proposed'):lines.append('Estudio registrado · '+', '.join(row['proposed']))
            lines.append(f"{row['audio']} fragmentos con voz · {row['frames']} imágenes · "+(', '.join(row['topics']) or 'sin patrón reconocido'))
            lines.append(row['excerpt'])
        lines.append(row['detail']+'\n')
    return '\n'.join(lines) or 'Esperando una emisión o un vídeo público sin transcripción.'
