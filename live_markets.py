"""Fixed public channels. Discovery never opens a browser or sends orders."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
import re
import subprocess
import time
from media_review import video_url

CHANNELS = (
    ('El Show del Trading','ES','UCvUwx8HOE6EBhpqQsINi-tQ'),
    ('Beecthor','ES','UCO5MrB8OoQ_nRzeB_ehPbFw'),
    ('Plan BTC','ES','UCYP50Ia1diVVE9fwVnqEyqQ'),
    ('Alejo Rolls','ES','UCiP4e9cG1Bv5EcvtrmjbRiw'),
    ('Gran Mago BTC','ES','@GranmagoBTC'),
    ('USA CryptoNoticias','ES','UCY8AYdix1el08AEFzzwS3Yg'),
    ('Bloomberg Television','EE. UU.','UCIALMKvObZNtJ6AmdCLP7Lg'),
    ('Kitco News','EN','UC9ijza42jVR3T6b8bColgvg'),
    ('CNBC Awaaz','India','UCQIycDaLsBpMKjOCeaKUYVg'),
    ('Crypto India','India','UCei4XXULXDpbhJIpevHZbqA'),
    ('テレ東BIZ','Japón','UCkKVQ_GNjd8FbAuT6xDcWgg'),
)
BY_NAME={name:channel for name,_,channel in CHANNELS}
MAX_AGE=300
SAMPLE_SECONDS=12

def public_client(**kwargs):
    import yt_dlp
    from youtube_support import options
    opts=options(socket_timeout=8,retries=0,extractor_retries=0,**kwargs)
    opts.pop('cookiefile',None)
    return yt_dlp.YoutubeDL(opts)

def probe(name,client=public_client):
    channel=BY_NAME[name]
    address='https://www.youtube.com/'+('' if channel.startswith('@') else 'channel/')+channel+'/streams'
    with client(extract_flat=True,playlistend=4,noplaylist=False) as ydl:
        try:feed=ydl.extract_info(address,download=False) or {}
        except Exception as error:
            if 'does not have a streams tab' not in str(error).lower():raise
            # Some tracked channels publish only recordings. Never count
            # the archive as live, even if the title says "EN DIRECTO".
            feed=ydl.extract_info(address.removesuffix('/streams')+'/videos',download=False) or {}
            for video in feed.get('entries') or ():
                if not video or video.get('live_status') in ('is_live','is_upcoming') or video.get('is_live'):continue
                if (video.get('channel_id') or feed.get('channel_id') or feed.get('id'))!=channel:continue
                identifier=video.get('id') or ''
                if re.fullmatch('[a-zA-Z0-9_-]{11}',identifier):
                    return dict(name=name,status='recorded',url=video_url('https://youtu.be/'+identifier),
                                title=' '.join(str(video.get('title','')).split())[:150])
            return dict(name=name,status='unconfirmed')
        for item in feed.get('entries') or ():
            if not item or item.get('live_status')!='is_live' and item.get('is_live') is not True:
                continue
            if not channel.startswith('@') and (item.get('channel_id') or feed.get('channel_id') or feed.get('id'))!=channel:
                continue
            identifier=item.get('id') or ''
            if not re.fullmatch('[a-zA-Z0-9_-]{11}',identifier):continue
            return dict(name=name,status='live',url=video_url('https://youtu.be/'+identifier),
                        title=' '.join(str(item.get('title','')).split())[:150])
    return dict(name=name,status='unconfirmed')

def rotate(previous,clock,fetch=probe):
    from youtube_support import classify_error
    rows={r['name']:r for r in previous.get('rows',[]) if isinstance(r,dict) and r.get('name') in BY_NAME}
    now=clock()
    due=[n for n in BY_NAME if rows.get(n,{}).get('retry',0)<=now]
    for name in sorted(due,key=lambda n:rows.get(n,{}).get('checked',0))[:2]:
        try:
            row=fetch(name)
        except Exception as error:
            code=classify_error(error)
            row=dict(name=name,status=code,retry=clock()+300)
            if code in ('RATE_LIMITED','AUTH_REQUIRED','ACCESS_DENIED'):
                rows[name]=dict(row,checked=clock())
                return dict(rows=list(rows.values()),pause=clock()+900,detail='YouTube · '+code+' · pausa de 15 min')
        rows[name]=dict(row,checked=clock())
    count=sum(r.get('status')=='live' and 0<=clock()-r.get('checked',0)<MAX_AGE for r in rows.values())
    return dict(rows=list(rows.values()),detail=f'{count} directos detectados · {len(rows)}/{len(BY_NAME)} canales consultados')

def current(row,now):
    try:
        return (row['name'] in BY_NAME and row['status']=='live' and 0<=now-row['checked']<MAX_AGE
                and video_url(row['url'])==row['url'])
    except (KeyError,ValueError,TypeError):return False

def stream(row,client=public_client):
    channel=BY_NAME[row['name']]
    with client(format='worst[protocol^=m3u8][height<=480]/worst[protocol^=m3u8]/worstaudio[protocol^=m3u8]/worst[protocol=https]/worstaudio[protocol=https]') as ydl:
        info=ydl.extract_info(video_url(row['url']),download=False)
    same=info.get('channel_id')==channel
    if channel.startswith('@'):
        same=str(info.get('uploader_id','')).casefold()==channel.casefold()
    if not same or info.get('live_status')!='is_live' or row['url']!='https://www.youtube.com/watch?v='+str(info.get('id')):
        raise ValueError('El canal o la emisión cambió.')
    url=info.get('url','')
    parsed=urlsplit(url)
    if (parsed.scheme!='https' or parsed.username or parsed.password or parsed.port is not None
        or not (parsed.hostname or '').endswith(('.googlevideo.com','.youtube.com'))):
        raise ValueError('No se pudo verificar el origen del directo.')
    return url

def preview_frames(exe,target):
    """Six bounded thumbnails in one local decode. A missing preview must
    never discard usable audio from the same clip."""
    try:
        result=subprocess.run([exe,'-nostdin','-loglevel','error','-protocol_whitelist','file,pipe',
            '-threads','1','-i',str(target),'-an','-vf','fps=1/2,scale=320:180:force_original_aspect_ratio=decrease',
            '-frames:v','6','-threads','1','-f','image2pipe','-vcodec','mjpeg','-'],
            capture_output=True,timeout=5,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        return tuple(chunk+b'\xff\xd9' for chunk in result.stdout.split(b'\xff\xd9')[:6]
                     if chunk.startswith(b'\xff\xd8') and len(chunk)<60000)
    except (OSError,subprocess.TimeoutExpired):
        return ()

def inspect_live(row,root,settings,cancel,show):
    """Bounded local clip. No use of desktop, microphone, user cookies or cloud."""
    import imageio_ffmpeg
    from media_review import sample
    from local_inference import PRIORITY
    if not current(row,time.time()):raise ValueError('Detección vencida. Actualiza Fuentes.')
    deadline=time.monotonic()+75
    def check():
        if cancel.is_set() or time.monotonic()>=deadline or PRIORITY.users:
            raise InterruptedError('Muestreo detenido o cedido a una tarea prioritaria.')
    check()
    url=stream(row)
    check()
    with TemporaryDirectory(prefix='akira_live_') as d:
        folder=Path(d)
        target=folder/'capture.mp4'
        args=[imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-loglevel','error','-protocol_whitelist',
              'https,tls,tcp,crypto','-rw_timeout','5500000',*(['-live_start_index','-1'] if 'm3u8' in url or 'manifest' in url else []),'-i',url,
              '-map','0:v:0?','-map','0:a:0','-t',str(SAMPLE_SECONDS),'-threads','1','-vf','fps=2,scale=480:-2',
              '-c:v','libx264','-preset','ultrafast','-ac','1','-ar','16000','-c:a','aac','-fs','8000000',str(target)]
        with subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as child:
            try:
                while child.poll() is None:
                    check()
                    cancel.wait(.15)
            finally:
                if child.poll() is None:child.kill()
            if child.returncode:raise RuntimeError('No se recibió una muestra reproducible.')
        check()
        if show is not None:
            frames=preview_frames(args[0],target)
            check()
            if frames:
                if hasattr(show,'sequence'):show.sequence(frames)
                else:show(frames[0])
        result=sample(target,SAMPLE_SECONDS,folder,root,settings,check)
        check()
        return dict(result,name=row['name'],url=row['url'],observed=time.time())

def classify(body):
    # Untrusted commentary can flag crowding for review. Never parse levels,
    # instructions, or an order direction. Require topic and cue together.
    topics={'BTC':r'\b(?:btc(?:usd[t]?)?|bitcoin)\b|ビットコイン|बिटकॉइन',
            'XAU':r'\b(?:xau(?:usd)?|gold|oro)\b|金価格|ゴールド|सोना|सोने'}
    cue=r'\b(?:fomo|euforia|euphoria|panic|pánico|panico|manía)\b|パニック|熱狂|घबराहट'
    flags={'BTC':False,'XAU':False}
    for line in re.split(r'[.!?。\n]',str(body)[:4000]):
        if len(line)>=600 or not re.search(cue,line,re.I):continue
        if re.search(r'\b(?:sin|no|not|never|ningun[ao]?|without)\b|なし|नहीं',line,re.I):continue
        assets=[asset for asset,rx in topics.items() if re.search(rx,line,re.I)]
        if len(assets)==1:flags[assets[0]]=True
    return flags

def crowd(samples,now):
    result={}
    for asset in ('BTC','XAU'):
        names=sorted({r['name'] for r in samples if r.get('name') in BY_NAME and
                      0<=now-r.get('observed',0)<600 and r.get('cues',{}).get(asset) is True})
        if names:result[asset]=names
    return result
