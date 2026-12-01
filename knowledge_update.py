"""Refresh dated retrievable knowledge; never modifies weights, code or trading rules."""
import copy,threading,time
from concurrent.futures import ThreadPoolExecutor,as_completed,TimeoutError
from reference_library import CATALOG,update_reference
from knowledge import KnowledgeStore

class KnowledgeUpdater:
    def __init__(self,cfg,root,emit=lambda row:None,clock=time.time,fetch=update_reference):
        self.cfg,self.root,self.emit,self.clock,self.fetch=cfg,root,emit,clock,fetch
        self.stop=threading.Event();self.wake=threading.Event();self.authorized=False;self.thread=None;self.next_due=0;self.announced=False
        self.status={'state':'LISTO','updated':None,'sources':[]};self.lock=threading.RLock()
        self.batch_timeout_seconds=65
        self.retries={};self.inflight={}
        self.pool=ThreadPoolExecutor(max_workers=4,thread_name_prefix='AkiraKnowledgeSource')
    def read(self):
        with self.lock:return copy.deepcopy(self.status)
    def start(self, initial_delay_seconds=0):
        if self.thread and self.thread.is_alive():return
        # Defer ONLY automatic, noncritical knowledge refresh. Explicit user
        # refresh overrides the delay via refresh(); MT5 is unaffected.
        if initial_delay_seconds and self.cfg.get('knowledge',{}).get('mode','automatic')=='automatic':
            self.next_due=max(self.next_due,self.clock()+max(0,float(initial_delay_seconds)))
        self.thread=threading.Thread(target=self.run,daemon=True,name='AkiraKnowledge');self.thread.start()
    def refresh(self):
        with self.lock:self.authorized=True;self.next_due=0
        self.wake.set()
    def close(self):
        self.stop.set();self.wake.set()
        self.pool.shutdown(wait=False,cancel_futures=True)
    def tick(self):
        options=self.cfg.get('knowledge',{});now=self.clock()
        # An explicit refresh is a one-shot request even with automation off.
        if now<self.next_due or (not options.get('enabled',True) and not self.authorized):return
        interval=max(3600,float(options.get('interval_hours',24))*3600)
        if options.get('mode','automatic')=='request' and not self.authorized:
            if not self.announced:
                self.announced=True;self.emit({'stage':'SOLICITUD','detail':'Hay fuentes de conocimiento por revisar. Puedes autorizar su actualización desde Ajustes.'})
            return
        with self.lock:self.authorized=False;self.announced=False;self.next_due=now+interval
        store=KnowledgeStore(self.root);jobs=[];rows=[]
        self.inflight={url:future for url,future in self.inflight.items() if not future.done()}
        for name,url,desc in CATALOG:
            old=store.get(url)
            fresh=old and now-float(old['fetched'])<interval
            # Revisit the old catalog landing pages once on upgrade, even when
            # their last read is recent. Keep their text until retrieval succeeds.
            migrated=old and (old['kind']!='reference_web' or old['status']=='indexed')
            if fresh and migrated:
                self.retries.pop(url,None)
                rows.append({'name':name,'url':url,'state':'EN CACHÉ','fetched':old['fetched'],'resolved_url':old.get('resolved_url')})
            elif self.retries.get(url,(0,0))[1]>now:
                rows.append({'name':name,'url':url,'state':'REINTENTO PROGRAMADO','fetched':old.get('fetched') if old else None,
                             'cached_content':bool(old),'retry_utc':self.retries[url][1]})
            else:jobs.append((name,url))
        # A slow first wave must not starve sources which never entered a worker.
        jobs.sort(key=lambda item:self.retries.get(item[1],(0,0))[0],reverse=True)
        with self.lock:self.status={**self.status,'state':'ACTUALIZANDO','sources':list(rows),
                                    'total':len(CATALOG),'processed':len(rows)}
        self.emit({'stage':'ACTUALIZANDO','detail':'Consultando las referencias públicas.',
                   'status':self.read()})
        received=set()
        def failed(name,url,exc):
            from network_tls import connection_message
            state,detail=connection_message(exc)
            old=store.get(url)
            attempts=self.retries.get(url,(0,0))[0]+1
            backoff=3600 if state=='CONEXIÓN SEGURA PENDIENTE' else 300*2**min(attempts-1,6)
            retry=self.clock()+min(interval,backoff)
            self.retries[url]=(attempts,retry)
            return {'name':name,'url':url,'state':state,'detail':detail,'retry_utc':retry,
                'fetched':old.get('fetched') if old else None,'cached_content':bool(old),
                'error':type(exc).__name__}
        try:
            pending={}
            for name,url in jobs:
                if self.stop.is_set():break
                try:
                    future=self.inflight.get(url) or self.pool.submit(self.fetch,self.root,url)
                except RuntimeError:
                    if self.stop.is_set():break
                    raise
                self.inflight[url]=future;pending[future]=(name,url)
            try:
                for future in as_completed(pending,timeout=self.batch_timeout_seconds):
                    if self.stop.is_set():break
                    name,url=pending[future];received.add(future)
                    try:
                        result=future.result();row={'name':name,'url':url,'state':'INDEXADA','fetched':result['fetched'],'characters':result['characters'],
                            'resolved_url':result.get('resolved_url'),'fallback':result.get('fallback',False)}
                        self.retries.pop(url,None)
                    except Exception as exc:row=failed(name,url,exc)
                    rows.append(row)
                    with self.lock:self.status.update(sources=copy.deepcopy(rows),processed=len(rows))
            except TimeoutError:
                pass
            for future,(name,url) in pending.items():
                if future not in received:
                    future.cancel();rows.append(failed(name,url,TimeoutError('Tiempo de espera de biblioteca agotado')))
        finally:
            self.inflight={url:future for url,future in self.inflight.items() if not future.done()}
        failures=[r for r in rows if r.get('error') or r.get('state')=='REINTENTO PROGRAMADO']
        retries=[retry for _,retry in self.retries.values() if retry>now]
        state='ACTUALIZACIÓN CANCELADA' if self.stop.is_set() else 'ACTUALIZACIÓN PARCIAL' if failures else 'ACTUALIZADO'
        with self.lock:
            if retries:self.next_due=min(self.next_due,min(retries))
            successful=[r['fetched'] for r in rows if r.get('state') in ('INDEXADA','EN CACHÉ')]
            self.status={'state':state,'updated':now,'sources':rows,'next_update':self.next_due,
                         'last_success':max(successful) if successful else self.status.get('last_success'),
                         'total':len(CATALOG),'processed':len(rows),'current':len(successful),
                         'cached':sum(bool(r.get('fetched')) for r in rows),
                         'documents':store.stats()['sources']}
        detail=('Biblioteca: '+str(len(successful))+'/'+str(len(CATALOG))+' fuentes vigentes. '+
            ('Quedaron '+str(len(failures))+' fuentes pendientes. Las ya guardadas siguen disponibles con su fecha; cada fuente tiene su propio reintento. ' if failures else '')+
            'Los artículos y documentos guardados se recuperan al conversar.')
        self.emit({'stage':state,'detail':detail,'status':self.read()})
        if options.get('automatic_cache',True):
            from cache_maintenance import candidates,clean
            try:clean(self.root,candidates(self.root,options.get('cache_days',14),self.clock))
            except (OSError,ValueError):pass
    def run(self):
        while not self.stop.is_set():
            try:self.tick()
            except Exception as exc:self.emit({'stage':'ERROR','detail':'Actualización de conocimiento: '+type(exc).__name__})
            self.wake.wait(30);self.wake.clear()
