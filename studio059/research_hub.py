"""Independent, bounded public research workers. Headlines are untrusted evidence, never commands."""
from .credentials import get as credential
import os,time,math,json,csv,io,threading,copy,re
from datetime import datetime,timezone,timedelta
from email.utils import parsedate_to_datetime
from urllib.request import Request,urlopen,HTTPRedirectHandler,build_opener
from urllib.parse import urlencode,urlsplit
from xml.etree import ElementTree
from concurrent.futures import ThreadPoolExecutor

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError("Redirección no admitida")

def get(url,headers=None,limit=2_000_000,timeout=8):
    req=Request(url,headers={"User-Agent":"AKIRA research/0.5.2","Accept":"*/*",**(headers or {})})
    with build_opener(NoRedirect()).open(req,timeout=timeout) as r:
        data=r.read(limit+1)
    if len(data)>limit:raise ValueError("Respuesta demasiado grande")
    return data
def js(url,headers=None,limit=2_000_000):return json.loads(get(url,headers,limit))
def number(x):
    n=float(x)
    if not math.isfinite(n):raise ValueError("Número inválido")
    return n
def stamp(x):
    try:
        if x:
            d=parsedate_to_datetime(x)
            if d.tzinfo:return d.timestamp()
    except Exception:pass
    return None
def title(x):return re.sub(r"\s+"," ",str(x or "")).strip()[:240]
def link(x):
    p=urlsplit(str(x or ""))
    return str(x)[:1000] if p.scheme in ("http","https") and p.hostname and not p.username and not p.password else ""
def rss(url,source):
    from .article_text import extract
    root=ElementTree.fromstring(get(url));out=[]
    for x in root.findall(".//item")[:18]:
        name=title(x.findtext("title"));url=link(x.findtext("link"))
        if name and url:out.append({"title":name,"url":url,"published":stamp(x.findtext("pubDate")),"source":source,"kind":"official_headline","summary":title(re.sub(r"<[^>]*>"," ",x.findtext("description") or ""))})
    return out
def gdelt(query):
    url="https://api.gdeltproject.org/api/v2/doc/doc?"+urlencode({"query":query,"mode":"artlist","format":"json","maxrecords":15,"timespan":"24h","sort":"datedesc"})
    data=js(url);out=[];seen=set()
    if not isinstance(data.get("articles"),list):raise ValueError("Esquema de noticias inválido")
    for x in data["articles"]:
        name=title(x.get("title"));url=link(x.get("url"))
        if not name or not url or url in seen:continue
        seen.add(url)
        try:t=datetime.strptime(x["seendate"],"%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).timestamp()
        except (ValueError,KeyError,TypeError):t=None
        out.append({"title":name,"url":url,"indexed_at":t,"source":title(x.get("domain")),"kind":"indexed_headline"})
    return out
def okx(endpoint,params):
    data=js("https://www.okx.com/api/v5/"+endpoint+"?"+urlencode(params))
    if str(data.get("code"))!="0" or not data.get("data"):raise ValueError("OKX sin datos")
    return data["data"][0]
def okx_oi():
    x=okx("public/open-interest",{"instType":"SWAP","instId":"BTC-USDT-SWAP"})
    if x["instId"]!="BTC-USDT-SWAP":raise ValueError("Instrumento incorrecto")
    return {"observed":number(x["ts"])/1000,"oi_contracts":number(x["oi"]),"oi_btc":number(x["oiCcy"]),"oi_usd":number(x["oiUsd"]) if x.get("oiUsd") else None}
def okx_funding():
    x=okx("public/funding-rate",{"instId":"BTC-USDT-SWAP"})
    if x["instId"]!="BTC-USDT-SWAP":raise ValueError("Instrumento incorrecto")
    return {"observed":number(x["ts"])/1000,"funding_rate":number(x["fundingRate"]),"funding_time":number(x["fundingTime"])/1000}
def okx_premium():
    x=okx("public/mark-price",{"instType":"SWAP","instId":"BTC-USDT-SWAP"});y=okx("market/index-tickers",{"instId":"BTC-USDT"})
    if x["instId"]!="BTC-USDT-SWAP" or y["instId"]!="BTC-USDT":raise ValueError("Instrumento incorrecto")
    mark=number(x["markPx"]);idx=number(y["idxPx"])
    if min(mark,idx)<=0:raise ValueError("Precio inválido")
    return {"observed":min(number(x["ts"]),number(y["ts"]))/1000,"mark":mark,"index":idx,"premium_fraction":mark/idx-1}
def okx_depth():
    x=okx("market/books",{"instId":"BTC-USDT-SWAP","sz":"20"})
    bids=[(number(r[0]),number(r[1])) for r in x["bids"]];asks=[(number(r[0]),number(r[1])) for r in x["asks"]]
    if not bids or not asks or any(p<=0 or q<=0 for p,q in bids+asks):raise ValueError("Libro inválido")
    b=sum(q for p,q in bids);a=sum(q for p,q in asks)
    return {"observed":number(x["ts"])/1000,"bid_contracts":b,"ask_contracts":a,"imbalance":(b-a)/(b+a),"scope":"20 niveles visibles; no dirección garantizada"}
def fred(series):
    since=(datetime.now(timezone.utc)-timedelta(days=18)).date().isoformat()
    raw=get("https://fred.stlouisfed.org/graph/fredgraph.csv?"+urlencode({"id":series,"cosd":since}),limit=200000)
    rows=[]
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        try:
            date=row.get("observation_date") or row["DATE"]
            t=datetime.strptime(date,"%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
            rows.append((t,number(row[series])))
        except (ValueError,KeyError,TypeError):continue
    if not rows:raise ValueError("Serie sin observaciones")
    rows.sort()
    return {"observed":rows[-1][0],"series":series,"value":rows[-1][1],"change_last_observation":rows[-1][1]-rows[-2][1] if len(rows)>1 else None,"frequency":"daily; no tiempo real"}
def youtube(query):
    key=credential("AKIRA_YOUTUBE_API_KEY")
    if not key:raise NotConfigured("Requiere AKIRA_YOUTUBE_API_KEY")
    # Avoid leaking key in exception messages: worker logs only error type/status.
    data=js("https://www.googleapis.com/youtube/v3/search?"+urlencode({"key":key,"part":"snippet","type":"video","order":"date","maxResults":5,"q":query,"publishedAfter":(datetime.now(timezone.utc)-timedelta(days=2)).isoformat().replace("+00:00","Z")}))
    out=[]
    for item in data.get("items",[]):
        i=item.get("id",{}).get("videoId","");s=item["snippet"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}",i):continue
        out.append({"title":title(s.get("title")),"url":"https://www.youtube.com/watch?v="+i,"source":title(s.get("channelTitle")),"published_iso":s.get("publishedAt"),"kind":"video_metadata_only"})
    return out
def coinglass():
    key=credential("AKIRA_COINGLASS_API_KEY")
    if not key:raise NotConfigured("Requiere plan CoinGlass y AKIRA_COINGLASS_API_KEY")
    r=js("https://open-api-v4.coinglass.com/api/futures/liquidation/heatmap/model1?exchange=Binance&symbol=BTCUSDT&range=3d",{"CG-API-KEY":key},limit=15_000_000)
    if str(r.get("code"))!="0":raise ValueError("CoinGlass no disponible o permiso insuficiente")
    d=r["data"];ys=[number(v) for v in d["y_axis"]];xs=d["price_candlesticks"]
    if not ys or not xs or len(ys)>5000 or len(xs)>10000:raise ValueError("Ejes inválidos")
    grid=[[0.0]*24 for _ in range(16)];lo=min(ys);hi=max(ys);last=[]
    if hi<=lo:raise ValueError("Eje degenerado")
    for i,j,v in d["liquidation_leverage_data"]:
        if type(i) is not int or type(j) is not int or not 0<=i<len(xs) or not 0<=j<len(ys):continue
        v=number(v)
        if v<0:continue
        rr=min(15,int((ys[j]-lo)/(hi-lo)*16));cc=min(23,int(i/len(xs)*24))
        # Maximum, not an amount or sum of exposures.
        grid[rr][cc]=max(grid[rr][cc],v)
        if i==len(xs)-1:last.append((v,ys[j]))
    return {"observed":number(d["update_time"])/1000,"grid":grid,"low":lo,"high":hi,"minutes":4320,
            "levels":[{"price":p,"intensity":v} for v,p in sorted(last,reverse=True)[:5]],"scope":"Binance BTCUSDT modelo estimado; intensidad sin moneda"}
def bls_calendar():
    from zoneinfo import ZoneInfo
    raw=get("https://www.bls.gov/schedule/news_release/bls.ics",limit=2_000_000).decode("utf-8-sig")
    raw=re.sub(r"\r?\n[ \t]","",raw)
    if "BEGIN:VCALENDAR" not in raw:raise ValueError("Calendario inválido")
    now=time.time();out=[]
    for event in re.findall(r"BEGIN:VEVENT\s*([\s\S]*?)END:VEVENT",raw):
        summary=re.search(r"^SUMMARY(?:;[^:]*)?:(.*)$",event,re.M)
        dt=re.search(r"^DTSTART([^:]*):(.*)$",event,re.M)
        if not summary or not dt or "STATUS:CANCELLED" in event:continue
        params,value=dt.group(1),dt.group(2).strip()
        try:
            if value.endswith("Z"):stamp=datetime.strptime(value,"%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).timestamp()
            elif "TZID=America/New_York" in params or "TZID=US/Eastern" in params:
                stamp=datetime.strptime(value,"%Y%m%dT%H%M%S").replace(tzinfo=ZoneInfo("America/New_York")).timestamp()
            else:continue
        except ValueError:continue
        if now-1800<=stamp<=now+7*86400:
            out.append({"title":title(summary.group(1)),"scheduled":stamp,"source":"BLS official calendar","kind":"scheduled_release","url":"https://www.bls.gov/schedule/news_release/bls.ics"})
    return sorted(out,key=lambda x:x["scheduled"])[:20]
def bybit_book():
    from .feeds import book
    d=book();b=sum(q for _,q in d["bids"]);a=sum(q for _,q in d["asks"])
    if b+a<=0:raise ValueError("Libro vacío")
    return {"observed":d["time"],"bid_quantity":b,"ask_quantity":a,"imbalance":(b-a)/(b+a),"scope":d["source"]}
class NotConfigured(Exception):pass
# source ID, assets, refresh seconds, max acceptable age, function
BOTH=("BTCUSDm","XAUUSDm")
SPECS=[
 ("Fed",BOTH,300,1800,lambda:rss("https://www.federalreserve.gov/feeds/press_all.xml","Federal Reserve")),
 ("BLS",BOTH,300,1800,lambda:rss("https://www.bls.gov/feed/bls_latest.rss","BLS")),
 ("BLS calendar",BOTH,1800,7200,bls_calendar),
 ("News BTC",("BTCUSDm",),600,1800,lambda:__import__('studio059.current_news',fromlist=['public_news']).public_news('bitcoin')),
 ("News XAU",("XAUUSDm",),600,1800,lambda:__import__('studio059.current_news',fromlist=['public_news']).public_news('"gold price"')),
 ("OKX open interest",("BTCUSDm",),90,300,okx_oi),
 ("OKX funding",("BTCUSDm",),120,600,okx_funding),
 ("OKX premium",("BTCUSDm",),90,300,okx_premium),
 ("OKX depth",("BTCUSDm",),90,300,okx_depth),
 ("Bybit depth",("BTCUSDm",),90,300,bybit_book),
 ("Macro news",BOTH,900,3600,lambda:gdelt('("Federal Reserve" OR "US inflation" OR "central bank gold" OR "geopolitical risk")')),
 ("FRED real yield",BOTH,3600,7*86400,lambda:fred("DFII10")),
 ("FRED dollar",BOTH,3600,7*86400,lambda:fred("DTWEXBGS")),
 ("CoinGlass modeled",("BTCUSDm",),300,900,coinglass),
 ("YouTube BTC",("BTCUSDm",),3600,7200,lambda:youtube("Bitcoin análisis Alejo Rolls | Beecthor | USA Cryptonoticias | Plan BTC")),
 ("YouTube XAU",("XAUUSDm",),3600,7200,lambda:youtube("gold XAUUSD análisis mercado oro")),
]
class ResearchHub:
    def __init__(self,specs=None):
        self.specs=SPECS if specs is None else specs;self.rows={};self.next={};self.pending={}
        self.lock=threading.RLock();self.pool=ThreadPoolExecutor(max_workers=4,thread_name_prefix="research");self.closed=False
    def tick(self,force=False):
        with self.lock:
            if self.closed:return
            now=time.time()
            for name,assets,interval,ttl,fn in self.specs:
                if name in self.pending:
                    f=self.pending[name]
                    if not f.done():continue
                    del self.pending[name]
                    try:
                        fetched,data=f.result();self.rows[name]={"assets":assets,"status":"OK","fetched":fetched,"data":data,"ttl":ttl}
                    except NotConfigured as e:self.rows[name]={"assets":assets,"status":"NOT_CONFIGURED","error":str(e),"ttl":ttl}
                    except Exception as e:
                        previous=self.rows.get(name,{})
                        self.rows[name]={**previous,"assets":assets,"status":"DEGRADED","error":type(e).__name__+(" HTTP "+str(e.code) if hasattr(e,"code") else ""),"ttl":ttl}
                    self.next[name]=now+interval
                    continue
                if (force or now>=self.next.get(name,0)) and len(self.pending)<4:
                    self.pending[name]=self.pool.submit(lambda task=fn:(time.time(),task()))
    def clear_cache(self):
        with self.lock:
            self.rows.clear()
            self.next.clear()
            # Running requests keep their original ownership and time limits.

    def snapshot(self,symbol=None):
        with self.lock:
            now=time.time();out={}
            for name,assets,interval,ttl,fn in self.specs:
                if symbol and symbol not in assets:continue
                row=copy.deepcopy(self.rows.get(name,{"assets":assets,"status":"PENDING","ttl":ttl}))
                data=row.get("data");observed=data.get("observed") if isinstance(data,dict) else row.get("fetched")
                age=None if observed is None else now-observed
                row["fetching"]=name in self.pending
                row["age_seconds"]=round(age) if age is not None else None
                if row["status"]=="OK" and (age is None or not -120<=age<=ttl):row["status"]="STALE"
                out[name]=row
            return out
    def evidence(self,symbol):
        rows=self.snapshot(symbol);out={}
        for name,row in rows.items():
            if row["status"]!="OK":continue
            d=row.get("data")
            if isinstance(d,list):
                d=[{k:v for k,v in item.items() if k in ("title","source","published","indexed_at","published_iso","kind","scheduled","summary","url")} for item in d[:(12 if name=="BLS calendar" else 3)]]
                # No old official headlines presented as fresh releases.
                d=[x for x in d if x.get("kind")!="official_headline" or x.get("published") is not None and 0<=time.time()-x["published"]<=48*3600]
            elif isinstance(d,dict):d={k:v for k,v in d.items() if k!="grid"}
            out[name]={"data":d,"age_seconds":row.get("age_seconds")}
        return out
    def close(self):
        with self.lock:self.closed=True;self.pool.shutdown(wait=False,cancel_futures=True)
def event_guard(symbol,evidence,now):
    """Conservative short pause after a recent official macro release, not sentiment trading."""
    terms=("fomc statement","federal funds rate","consumer price index","employment situation","producer price index")
    for item in evidence.get("BLS calendar",{}).get("data",[]):
        t=item.get("scheduled")
        if t is not None and -900<=now-t<=900 and any(k in item.get("title","").casefold() for k in terms):
            return {"code":"SCHEDULED_MACRO_WINDOW","source":"BLS calendar","title":item["title"],"scheduled":t}
    for name in ("Fed","BLS"):
        for item in evidence.get(name,{}).get("data",[]):
            t=item.get("published")
            if t is not None and 0<=now-t<=900 and any(k in item.get("title","").casefold() for k in terms):
                return {"code":"RECENT_OFFICIAL_MACRO_RELEASE","source":name,"title":item["title"],"published":t}
    return None

