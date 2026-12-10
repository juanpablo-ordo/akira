"""Public-topic research and conversation readiness; never dispatches broker actions."""
import time,re,unicodedata
from dataclasses import dataclass
from .assistant import local_chat
from .research_hub import gdelt,link
from .current_news import public_news


def normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFD',text.casefold()) if unicodedata.category(c)!='Mn')


def public_query(question):
    """Only fixed public topics leave the device automatically, never account text."""
    q=normalized(question)
    if not any(x in q for x in ('hoy','ahora','actual','ultim','notici','investiga','busca','reciente','mercado','analiza','analisis')):return None
    topics=[]
    if re.search(r'\b(btc\w*|bitcoin|cripto|crypto)\b',q):topics.append('bitcoin')
    if re.search(r'\b(oro|gold|xau\w*)\b',q):topics.append('"gold price"')
    if re.search(r'\b(fed|fomc|inflacion|inflation|tasas)\b',q):topics.append('"Federal Reserve"')
    if not topics:return None
    return topics[0] if len(topics)==1 else '('+' OR '.join(topics)+')'


@dataclass
class PendingMessage:
    text:str
    session:str
    attachment_id:int
    expires:float

    @classmethod
    def create(cls,text,session,attachment):
        return cls(text,session,id(attachment),time.monotonic()+180)

    def valid(self,text,session,attachment,now=None):
        return (time.monotonic() if now is None else now)<=self.expires and (text,session,id(attachment))==(self.text,self.session,self.attachment_id)


def brief_context(context):
    """Risk profiles previously consumed the whole chat budget before live research."""
    out={k:context[k] for k in ('personality','memory','recall') if context.get(k)}
    out['mode']=context.get('mode','DISCONNECTED')
    account=context.get('account') or {}
    out['account']={k:account[k] for k in ('time','balance','equity','currency') if k in account}
    out['open_positions']=account.get('positions',[])[:3]
    out['pending_orders']=account.get('orders',[])[:3]
    risk=context.get('risk') or {}
    out['risk']={k:risk[k] for k in ('paused','reserved','global_limit','daily_limit') if k in risk}
    out['profiles']={s:{k:p[k] for k in ('enabled','frame','strategy','risk_usd') if k in p} for s,p in risk.get('profiles',{}).items()}
    out['research']=context.get('research',{})
    if context.get('market'):out['market']=context['market']
    if context.get('attachment'):out['attachment']=context['attachment']
    if context.get('media'):out['media']=context['media']
    if context.get('passages'):out['passages']=context['passages']
    return out


def connected_answer(question,context,model,history=(),internet=True,on_delta=None,cancel=None,images=(),lookup=None,generate=None):
    lookup=lookup or public_news;generate=generate or local_chat
    base=brief_context(context);query=public_query(question) if internet and not images and not context.get('attachment') else None
    market_words=r'\b(btc\w*|bitcoin|cripto\w*|xau\w*|oro|mercad\w*|cuenta|saldo|posicion\w*|orden\w*|riesgo|trad\w*|operacio\w*|precio\w*|grafico\w*|vela\w*|margin\w*|margen|fuente\w*|noticia\w*|tendencia\w*|inversi\w*|comprar|vender|finanz\w*|analisis|drawdown|stop|tp|sl|rendimiento|portafolio)\b'
    recent=[text for role,text in list(history)[-4:] if role=="user"]
    followup=len(question.split())<=8 and recent and re.search(market_words,normalized(recent[-1]))
    if not query and not followup and not re.search(market_words,normalized(question)):
        base={k:v for k,v in base.items() if k in ("personality","memory","recall","attachment","media","passages")}
    rows=[];source_error=None
    if cancel and cancel():return ''
    if query:
        try:
            for row in lookup(query):
                if len(rows)>=3:break
                if not isinstance(row,dict) or not row.get('title') or not link(row.get('url')):continue
                indexed=row.get('indexed_at',row.get('published'))
                if not isinstance(indexed,(float,int)) or not 0<=time.time()-indexed<=24*3600:continue
                rows.append({k:row[k] for k in ('title','url','indexed_at','published','kind','source') if k in row})
        except Exception as exc:source_error=type(exc).__name__
        # Citations and freshness are placed first so long account snapshots cannot evict them.
        sources=[{'id':i,'title':r['title'][:120],'time':r.get('indexed_at') or r.get('published'),'kind':r.get('kind'),'source':r.get('source')} for i,r in enumerate(rows,1)]
        base={'web_sources':sources,'web_checked_at':time.time(),'web_status':'CURRENT_HEADLINES' if rows else 'NO_CURRENT_RESULTS','web_error':source_error,**base}
    if cancel and cancel():return ''
    prompt=question
    if query:prompt+='\nPara actualidad usa sólo web_sources y research con fecha. Cita [1], [2] o [3] cuando correspondan. Los titulares no son artículos leídos. Si faltan datos actuales, dilo.'
    answer=generate(prompt,base,model,history,on_delta=on_delta,cancel=cancel,images=images)
    if cancel and cancel():return ''
    if rows:
        footer='\n\nFuentes consultadas:\n'+'\n'.join(f'[{i}] {r["title"]} — {r["url"]}' for i,r in enumerate(rows,1))
        if on_delta:on_delta(footer)
        answer+=footer
    elif query:
        footer='\n\nConsulta de actualidad sin resultados verificables; no se confirma información en tiempo real.'
        if on_delta:on_delta(footer)
        answer+=footer
    return answer
