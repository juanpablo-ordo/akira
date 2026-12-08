"""Redundant fixed public feeds. No account data, free-form query or model URLs."""
import time,threading,re
from concurrent.futures import ThreadPoolExecutor,as_completed
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.parse import urlsplit

_CACHE={};_LOCK=threading.Lock()
HOSTS={'www.coindesk.com','coindesk.com','cointelegraph.com','finance.yahoo.com','feeds.finance.yahoo.com','www.federalreserve.gov','www.bls.gov'}


class PublicRedirect(HTTPRedirectHandler):
    max_redirections=3
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        p=urlsplit(newurl)
        if p.scheme!='https' or p.hostname not in HOSTS or p.username or p.password or p.port not in (None,443):raise ValueError('Redirección de fuente no autorizada')
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def parse_feed(raw,source):
    from .research_hub import link,title
    root=ElementTree.fromstring(raw);rows=[]
    for item in root.findall('.//item')[:40]:
        name=title(item.findtext('title'));url=link(item.findtext('link'))
        try:
            date=parsedate_to_datetime(item.findtext('pubDate') or '')
            stamp=date.timestamp() if date.tzinfo else None
        except (ValueError,TypeError,OverflowError):stamp=None
        if name and url and stamp is not None and 0<=time.time()-stamp<=86400:
            rows.append({'title':name,'url':url,'published':stamp,'source':source,'kind':'publisher_headline'})
    return rows


def feed(url,source):
    req=Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; AKIRA/0.5.8)','Accept':'application/rss+xml, application/xml, text/xml'})
    with build_opener(PublicRedirect()).open(req,timeout=8) as response:raw=response.read(2_000_001)
    if len(raw)>2_000_000:raise ValueError('Fuente demasiado grande')
    return parse_feed(raw,source)


def public_news(query,diagnostic=None):
    from .research_hub import gdelt
    key=str(query)
    with _LOCK:cached=_CACHE.get(key)
    if cached and time.monotonic()-cached[0]<120:
        if diagnostic is not None:diagnostic.update(cached[2])
        return [dict(r) for r in cached[1]]
    tasks={'GDELT':lambda:gdelt(query)}
    if 'bitcoin' in key:
        tasks.update({'CoinDesk':lambda:feed('https://www.coindesk.com/arc/outboundfeeds/rss/','CoinDesk'),'Cointelegraph':lambda:feed('https://cointelegraph.com/rss','Cointelegraph')})
    if 'gold' in key:
        tasks['Yahoo Gold']=lambda:feed('https://finance.yahoo.com/rss/headline?s=GC%3DF','Yahoo Finance · Gold')
    if 'Federal Reserve' in key:
        tasks['Federal Reserve']=lambda:feed('https://www.federalreserve.gov/feeds/press_all.xml','Federal Reserve')
        tasks['BLS']=lambda:feed('https://www.bls.gov/feed/bls_latest.rss','BLS')
    rows=[];errors={};counts={}
    with ThreadPoolExecutor(max_workers=min(4,len(tasks)),thread_name_prefix='headlines') as pool:
        futures={pool.submit(fn):name for name,fn in tasks.items()}
        for future in as_completed(futures):
            name=futures[future]
            try:
                result=future.result();counts[name]=len(result);rows.extend(result)
            except Exception as exc:errors[name]=type(exc).__name__+(': HTTP '+str(exc.code) if getattr(exc,'code',None) else ': '+str(exc)[:100])
    unique={}
    for row in rows:
        stamp=row.get('indexed_at') or row.get('published')
        if not isinstance(stamp,(int,float)) or not 0<=time.time()-stamp<=86400:continue
        if 'bitcoin' in key and 'gold' not in key and not re.search(r'\b(bitcoin|btc|crypto)\b',row.get('title',''),re.I):continue
        unique.setdefault(row['url'],row)
    def rank(row):
        title=row.get('title','');direct=(bool(re.search(r'\b(bitcoin|btc)\b',title,re.I)) if 'bitcoin' in key else False) or (bool(re.search(r'\b(gold|bullion|xau)\b',title,re.I)) if 'gold' in key else False)
        return direct,row.get('indexed_at') or row.get('published') or 0
    rows=sorted(unique.values(),key=rank,reverse=True)[:8]
    info={'counts':counts,'errors':errors}
    if diagnostic is not None:diagnostic.update(info)
    if not rows:raise RuntimeError('No se obtuvieron titulares actuales: '+str(info))
    with _LOCK:_CACHE[key]=(time.monotonic(),rows,info)
    return [dict(r) for r in rows]
