"""UI-independent Studio controller; the existing actor remains the sole MT5 writer."""
from __future__ import annotations
import copy,json,os,queue,threading,time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from assistant_akira import AkiraAssistant
from command_bridge import CommandBridge
from execution import Reporter
from runtime import run_session
from settings import load_config,save_config,desktop_release_config,DEFAULT
from settings_effects import validate_form,changes
from notification_center import NotificationCenter,safe_text
from mt5_connection import target_signature,account_identity,confirmation_matches


class ConfigSnapshot(dict):
    def __init__(self,data):
        super().__init__(data);self.baseline=copy.deepcopy(dict(data));self.dirty_paths=set()


class StudioController:
    def __init__(self,folder,preview=False,start_actor=True):
        self.folder=Path(folder);self.folder.mkdir(parents=True,exist_ok=True)
        config_path=self.folder/'akira_config.json'
        saved=load_config(config_path if config_path.exists() else DEFAULT)
        self.preview=bool(preview)
        self.cfg=ConfigSnapshot(desktop_release_config(saved) if start_actor and not preview else saved)
        if not config_path.exists():save_config(self.cfg,config_path)
        self.commands=queue.Queue(maxsize=128);self.bridge=CommandBridge(self.commands)
        self.events=queue.Queue(maxsize=512);self.stop=threading.Event();self.view={};self._latest=None;self._snapshot_lock=threading.Lock();self.last_snapshot_at=0
        self._last_report_view=None
        self.monitor=(None,None)
        self._text_preview=None
        self._preview_lock=threading.Lock()
        from assistant_controls import AssistantControls
        self.assistant_controls=AssistantControls()
        self._settings_lock=threading.RLock();self._save_serial=0;self.log_rows=deque(maxlen=300);self._jobs=set();self._jobs_lock=threading.Lock()
        self.settings_io=ThreadPoolExecutor(max_workers=1,thread_name_prefix='AkiraPreference');self.io=ThreadPoolExecutor(max_workers=3,thread_name_prefix='AkiraStudioIO');self.chat_busy=False;self.closed=False
        self.notices=NotificationCenter(self.folder);self.network=None;self.online=None;self.last_evidence=-100
        self.voice=None;self.call_conversation=None;self.voice_rows=[];self.resources={};self._usage_due=0;self._usage_loading=False
        self._closure_seen=set();self._pending_signature=None
        self.update_cancel=threading.Event();self.update_offer=None;self.update_artifact=None
        self._update_due=0
        self.reporter=Reporter(self.folder/'logs',callback=lambda row:self.emit('log',row),console=False)
        self.assistant=AkiraAssistant(self.cfg,self.folder,trade_callback=self.bridge.request,
            progress_callback=lambda row:self.emit('chat_progress',row),auto_prepare=False)
        self.assistant.media_permission=self.media_permission
        self.assistant.snapshot_reader=lambda:self.view
        self._runtime_cfg=copy.deepcopy(self.cfg)
        self.actor=None;self._services_started=False

    def start_services(self):
        """Start only after the UI is constructed; a failed window cannot own an actor."""
        if self._services_started or self.closed:return
        self._services_started=True;self.bridge.starting=True
        if not self.preview:
            from akira_secrets import protect_existing
            self.job('protect_existing_credentials',protect_existing)
        self._start_actor()
        if not self.preview:
            from connectivity import ConnectivityMonitor,internet_available
            self.network=ConnectivityMonitor(lambda row:self.emit('network',row),check=lambda:time.monotonic()-self.last_evidence<5 or internet_available());self.network.start()
            from knowledge_update import KnowledgeUpdater
            self.knowledge=KnowledgeUpdater(self.cfg,self.folder,lambda row:self.emit('knowledge',row));self.knowledge.start(initial_delay_seconds=45)
            self.check_updates()
            result_path=self.folder/'state'/'update-result.json'
            if result_path.is_file():
                try:
                    result=json.loads(result_path.read_text(encoding='utf-8'))
                    if result.get('status')=='PASSED':
                        self.notify('AKIRA actualizado','Ya estás usando AKIRA '+str(result.get('version',''))+'. Tus datos se conservan.')
                    else:
                        self.notify('Actualización no completada',str(result.get('error','Se conservó la versión anterior.')),'warning')
                    result_path.unlink()
                except (OSError,ValueError):pass

    def _start_actor(self):
        if self.closed or (self.actor and self.actor.is_alive()):return
        self._runtime_cfg=copy.deepcopy(self.cfg)
        self.actor=threading.Thread(target=run_session,args=(self._runtime_cfg,self.folder,self.reporter,self.stop,self.commands,self.publish,self.preview),name='AkiraMT5',daemon=True);self.actor.start()

    def reconnect_mt5(self):
        """Wake the sole MT5 owner; the GUI never calls the terminal API."""
        if self.closed or self.preview:return False
        if not self._services_started:self.start_services();return True
        if not self.actor or not self.actor.is_alive():self._start_actor();return True
        try:self.commands.put_nowait({'action':'reconnect_mt5'})
        except queue.Full:self.emit('error','Hay solicitudes pendientes. Espera un momento antes de reconectar.');return False
        return True

    def emit(self,kind,data):
        if self.closed:return
        # Progress contains the entire partial answer, never a delta. Coalesce
        # tokens before the bounded event queue so the final reply can get in.
        if kind=='chat_progress' and data.get('stage')=='RESPONDIENDO':
            with self._preview_lock:self._text_preview=data
            return
        if kind=='chat_reply':
            with self._preview_lock:self._text_preview=None
        try:self.events.put_nowait({'kind':kind,'data':data})
        except queue.Full:
            # Financial events are durably recorded by Reporter before delivery.
            # Only an overrun of the display queue is discarded; never commands.
            self._display_overrun=True

    def use_open_mt5_account(self,terminal_path=''):
        """Adopt only an actor-verified account; keep all risk preferences."""
        if self.closed or self.preview:return False
        if not self._services_started:self.start_services()
        elif not self.actor or not self.actor.is_alive():self._start_actor()
        def adopt():
            if self.closed:return {'ok':False,'cancelled':True}
            # Persist the pause before inspecting a different terminal. The actor
            # consumes this message first, even when its previous login failed.
            with self._settings_lock:
                paused=validate_form(copy.deepcopy(self.cfg));paused['mode']='observe'
                save_config(paused,self.folder/'akira_config.json')
                self.commands.put({'action':'apply_settings','config':paused,'changed_paths':['mode']})
                self.cfg=ConfigSnapshot(copy.deepcopy(paused));self.assistant.cfg=self.cfg
                if hasattr(self,'knowledge'):self.knowledge.cfg=self.cfg
                self.emit('settings_saved',{'config':copy.deepcopy(paused),'submitted':paused,'paths':['mode'],
                    'result':{'ok':True,'connection_pending':True},'saved':True})
            detected=self.bridge.request({'action':'inspect_mt5','terminal_path':terminal_path},cancel_event=self.stop)
            if self.closed or self.stop.is_set():return {'ok':False,'cancelled':True}
            if not detected.get('ok'):raise RuntimeError(detected.get('error') or 'No se pudo comprobar la cuenta de MT5. Mantén MT5 abierto e inténtalo de nuevo.')
            login,server=int(detected['login']),str(detected['server']).strip()
            if not login or not server:raise ValueError('MT5 no confirmó el número y el servidor de la cuenta.')
            with self._settings_lock:
                previous=copy.deepcopy(self.cfg);merged=copy.deepcopy(previous)
                # An automatically detected executable stays in connection
                # metadata. Do not turn detection into a pinned old terminal.
                merged.update(mode='observe',expected_login=login,expected_server=server,terminal_path=str(terminal_path or '').strip())
                merged=validate_form(merged);paths=[r['path'] for r in changes(previous,merged)]
                save_config(merged,self.folder/'akira_config.json')
                self.commands.put({'action':'apply_settings','config':copy.deepcopy(merged),'changed_paths':paths})
                self.cfg=ConfigSnapshot(copy.deepcopy(merged));self.assistant.cfg=self.cfg
                if hasattr(self,'knowledge'):self.knowledge.cfg=self.cfg
                self.emit('settings_saved',{'config':copy.deepcopy(merged),'submitted':merged,'paths':paths,
                    'adopted_mt5_account':True,'result':{'ok':True,'account_confirmation_required':True},'saved':True})
            return {'ok':True,'detail':'Cuenta de MT5 guardada en Solo análisis. Al conectar, pulsa Activar operativa si deseas autorizarla.'}
        return self.job('use_open_mt5_account',adopt,'mt5_account_detected',executor=self.settings_io)

    def publish(self,view):
        with self._snapshot_lock:
            self.monitor=view.pop('_monitor',(None,None))
            self._latest=view

    def poll(self):
        if (self._services_started and not self.preview and not self.closed
                and time.monotonic()>=self._update_due):
            self.check_updates()
        with self._snapshot_lock:view=self._latest;self._latest=None
        results=[]
        if view is not None:
            self.view=view;self.last_snapshot_at=time.monotonic();self.bridge.connected=bool(view.get('connected'));self.bridge.starting=False
            if view.get('connected') and view.get('account_ref'):self._last_report_view=view
            adoption=view.get('account_adaptation') or {}
            if adoption and adoption.get('at')!=getattr(self,'_account_adaptation_seen',None):
                self._account_adaptation_seen=adoption['at']
                self.job('persist_detected_account',lambda:self.persist_detected_account(adoption),executor=self.settings_io)
            from connectivity import recently_connected
            if recently_connected(view):self.last_evidence=time.monotonic()
            results.append({'kind':'snapshot','data':view})
            self.job('operation_notices',lambda:self.operation_notices(view))
        with self._preview_lock:
            preview=self._text_preview
            self._text_preview=None
        if preview:results.append(dict(kind='chat_progress',data=preview))
        for _ in range(120):
            try:row=self.events.get_nowait()
            except queue.Empty:break
            if row['kind']=='network':
                self.online=row['data']['online']
                if type(self.online) is bool:
                    try:self.commands.put_nowait({'action':'network_state','online':self.online})
                    except queue.Full:self.emit('error','Cola del motor llena; revisa el terminal antes de reenviar.')
                    if not self.online:self.notify('Sin Internet','Entradas que necesitan conexión en pausa. Reintento automático activo.','warning')
                    else:
                        self.notify('Conexión recuperada','Se comprobarán cotizaciones, órdenes y posiciones antes de nuevos envíos.')
                        if hasattr(self,'knowledge'):self.knowledge.refresh()
            elif row['kind']=='log':self.log_rows.appendleft(row['data'])
            results.append(row)
        return results

    def persist_detected_account(self,adoption):
        """Merge only actor-observed identity; never replace unrelated preferences."""
        with self._settings_lock:
            current=self.view.get('account') or {}
            if (current.get('login'),current.get('server'))!=(adoption['login'],adoption['server']) or self.view.get('mode')!='observe':return
            merged=copy.deepcopy(dict(self.cfg))
            merged.update(mode='observe',expected_login=adoption['login'],expected_server=adoption['server'],operation_profile=adoption['operation_profile'])
            merged=validate_form(merged);paths=[r['path'] for r in changes(self.cfg,merged)]
            save_config(merged,self.folder/'akira_config.json')
            self.cfg=ConfigSnapshot(merged);self.assistant.cfg=self.cfg
            if hasattr(self,'knowledge'):self.knowledge.cfg=self.cfg
            self.emit('settings_saved',{'config':copy.deepcopy(merged),'submitted':copy.deepcopy(merged),'paths':paths,
                'adopted_mt5_account':True,'result':{'ok':True,'account_confirmation_required':True},'saved':True})
            self.notify('Cuenta de MT5 detectada',adoption['detail'])

    def job(self,name,function,event=None,executor=None):
        with self._jobs_lock:
            if self.closed or name in self._jobs or len(self._jobs)>=24:return False
            self._jobs.add(name)
        def run():
            try:
                result=function()
                if event:self.emit(event,result)
            except Exception as error:
                detail=safe_text(type(error).__name__+': '+str(error))
                # The visible error must also be discoverable in the activity feed.
                try:self.reporter.event('AKIRA','ERROR | '+detail,state='ERROR',detail=detail,severity='ERROR')
                except OSError:pass
                self.emit('error',detail)
            finally:
                with self._jobs_lock:self._jobs.discard(name)
        (executor or self.io).submit(run);return True

    def request(self,command):
        name='command:'+str(time.monotonic_ns())
        return self.job(name,lambda:{**self.bridge.request(command),'command':command},'command_result')

    def notify(self,title,body,severity='info'):
        if self.notices.add(title,safe_text(body),severity=severity):
            self.emit('notice',{'title':title,'body':safe_text(body),'severity':severity})

    def operation_notices(self,view):
        for row in view.get('position_closures') or []:
            key=row.get('id')
            if row.get('state')!='CONFIRMADO MT5' or not key or key in self._closure_seen:continue
            self._closure_seen.add(key);currency=row.get('currency') or (view.get('account') or {}).get('currency','USD')
            title=str(row['symbol'])+' · operación cerrada';body=f"#{row['ticket']} · neto {float(row['net']):+.2f} {currency}\nMotivo: {row.get('cause','Sin causa recibida')}";severity='warning' if float(row['net'])<0 else 'info'
            if self.notices.add_once(title,body,key,severity=severity):self.emit('notice',{'title':title,'body':body,'severity':severity,'financial':True})
        signature=tuple(sorted((str(o.get('ticket')),o.get('entry'),o.get('sl'),o.get('tp')) for o in view.get('orders') or [] if o.get('owned')))
        if self._pending_signature is not None and signature!=self._pending_signature and self.cfg['desktop'].get('notify_pending_change',True):self.notify('Pendientes actualizadas','MT5 confirmó un cambio en el mapa. Consulta los tickets y niveles en Cuenta.')
        self._pending_signature=signature
        # A failed stop improvement is financially relevant even if entry
        # permissions or a source review are blocked. Persistent deduplication
        # avoids a popup on every engine tick or application restart.
        for ticket,meta in (view.get('position_management') or {}).items():
            if not isinstance(meta,dict):continue
            warning=str(meta.get('protection_configuration_warning') or '')
            failed=meta.get('protection_last_error') or {}
            discrepancy=meta.get('stop_discrepancy') or {}
            if discrepancy:
                state=str(discrepancy.get('state') or '')
                original=discrepancy.get('initial_sl');live=discrepancy.get('observed_sl')
                key=f'stop-discrepancy:{ticket}:{original}:{live}:{state}'
                title=f'Diferencia de Stop Loss · #{ticket}'
                body=f'Última diferencia observada entre el SL original {original} y el SL del bróker {live}. {state}.'
                if self.notices.add_once(title,body,key,severity='warning',category='trading'):
                    self.emit('notice',{'title':title,'body':body,'severity':'warning','financial':True})
            if warning:
                key='protection:config:'+str(ticket)+':'+__import__('hashlib').sha256(warning.encode()).hexdigest()[:12]
                if self.notices.add_once('Protección por configuración · #'+str(ticket),
                        warning,key,severity='warning',category='trading'):
                    self.emit('notice',{'title':'Protección por configuración · #'+str(ticket),
                        'body':warning,'severity':'warning','ticket':ticket})
            elif failed and 0<=time.time()-float(failed.get('at_utc',0))<=180:
                key='protection:blocked:'+str(ticket)+':'+str(int(float(failed.get('at_utc',0))//600))
                reason=str(failed.get('reason') or 'MT5 no confirmó la mejora del SL.')
                if self.notices.add_once('SL sin modificar · #'+str(ticket),
                        reason,key,severity='warning',category='trading'):
                    self.emit('notice',{'title':'SL sin modificar · #'+str(ticket),
                        'body':reason,'severity':'warning','ticket':ticket})

    def ask(self,message,use_cloud=False):
        message=str(message).strip()
        if not message or self.chat_busy or 'check_ai_provider' in getattr(self,'_jobs',()) or 'repair_ai' in getattr(self,'_jobs',()) or getattr(self.assistant,'_repair_loading',False):return False
        self.chat_busy=True;self.assistant.reset_cancel();snapshot={**self.view,'network_available':self.online if self.online is not None else self.view.get('network_available',True)}
        self.last_chat_message=message
        cid=self.assistant.chats.active
        def run():
            try:
                from studio_guidance import fresh_answer
                answer=fresh_answer(message,self.view) or self.assistant_controls.reply(self,message,'chat:'+str(cid))
                if answer is None:
                    receipt=getattr(getattr(self.assistant,'_managed_model',None),'thread_generation',None)
                    if receipt is not None:receipt.model=''
                    dual=getattr(self.assistant,'dual',None)
                    if dual:
                        dual.turn.reviewer=''
                        dual.turn.reason=''
                    answer=self.assistant.reply(message,snapshot,use_cloud=bool(use_cloud))
                    kind=getattr(self.assistant,'_last_response_kind','direct')
                    origin={'direct':'respuesta directa','cloud':'proveedor en la nube','model':getattr(receipt,'model','') or 'modelo sin identificar'}
                    if dual and kind=='model':
                        origin['model']=dual.origin(origin['model'])
                    self.assistant_controls.remember_origin('chat:'+str(cid),origin.get(kind,'sin identificar'))
                else:
                    self.assistant._last_response_kind='direct'
                    self.assistant._last_response_error=''
                    self.assistant._last_completion={}
                    with self.assistant.lock:
                        if self.assistant.chats.active==cid and not self.assistant.is_trade_control_message(message):
                            self.assistant._remember_turn(message,answer)
                        else:
                            self.assistant.chats.append('user',message,cid)
                            self.assistant.chats.append('assistant',answer,cid)
                self.emit('chat_reply',{'text':answer,'chat':cid,'error':bool(getattr(self.assistant,'_last_response_error','')),
                    'origin':getattr(self.assistant,'_last_response_kind','direct'),
                    'truncated':bool(getattr(self.assistant,'_last_completion',{}).get('truncated'))})
            except Exception as error:
                from conversation_core import failure_text
                answer=failure_text(error)
                try:
                    rows=self.assistant.chats.history(limit=2,cid=cid)
                    if not rows or rows[-1]!={'role':'user','text':message}:self.assistant.chats.append('user',message,cid)
                    self.assistant.chats.append('assistant',answer,cid)
                except Exception:pass
                self.emit('chat_reply',{'text':answer,'chat':cid,'error':True})
            finally:self.chat_busy=False
        self._chat_thread=threading.Thread(target=run,name='AkiraInteractiveChat',daemon=True)
        self._chat_thread.start();return True

    def media_permission(self,request):
        if self.closed or request.cancel.is_set():
            return 'deny'
        self.notify('Permiso para revisar un vídeo','Revisa el enlace y elige una acción en AKIRA.')
        self.emit('media_permission',request)
        return request.wait()

    def cancel_chat(self):
        self.assistant.cancel_current_reply()

    def begin_call(self,voice):
        self.end_call()
        from voice_conversation import CallConversation
        from voice_session import voice_matches_language
        def find_voice(language):
            if voice_matches_language(voice.voice,language):return voice.voice
            return next((row for row in self.voice_rows if row.get('installed') and voice_matches_language(row,language)),None)
        def save_turn(heard,answer):
            if self.cfg['studio'].get('save_call_transcripts',False):
                self.assistant.chats.record_call_turn(voice.session_id,heard,answer)
        self.call_conversation=CallConversation(self.assistant,lambda:self.cfg,lambda:self.view,voice,
                                               operation=self.call_operation,find_voice=find_voice,
                                               save_turn=save_turn if self.cfg['studio'].get('save_call_transcripts',False) else None)
        self.call_conversation.on_origin=lambda origin:self.assistant_controls.remember_origin('call:'+str(voice.session_id),origin)
        self.call_conversation.prepare()

    def call_operation(self,text,snapshot):
        """Use the same actor and operational answer as the chat for consultations."""
        from conversation_intent import nonliteral_hint
        from conversation_state import is_operational
        from decision_brain import fast_command,instant_review,simple_order_request,trade_result_text
        from mentor_context import diagnostic_reply,system_question
        if nonliteral_hint(text):return None
        from studio_guidance import fresh_answer
        current=fresh_answer(text,snapshot or {})
        if current:return current
        from studio_presenter import risk_question,entry_explanation
        if risk_question(text):
            return entry_explanation(snapshot,bool(self.cfg.get('desktop',{}).get('privacy',True)))
        from identity_lookup import subject
        if subject(text):return None
        if getattr(self,'voice',None) and hasattr(self,'assistant_controls'):
            answer=self.assistant_controls.reply(self,text,'call:'+str(self.voice.session_id))
            if answer is not None:return answer
        simple=simple_order_request(text)
        if simple=='ALL':return '¿Quieres que revise una propuesta de Bitcoin o de oro?'
        if simple or is_operational(text) or system_question(text):
            command={'action':'assistant_analyze_pending','symbol':simple} if simple else None
        else:
            command=fast_command(text,analysis_only=True)
            if not command:return instant_review(text,snapshot,now=time.time())
        if command:
            result=self.bridge.request(command)
            answer=trade_result_text(result)
            return answer+'\nPara enviar una candidata vigente, selecciónala y confírmala en Pendientes.' if simple else answer
        if self.bridge.connected:
            result=self.bridge.request({'action':'assistant_snapshot'})
            if result.get('ok') and result.get('snapshot'):snapshot=result['snapshot']
        return diagnostic_reply(text,snapshot,time.time()) or self.assistant._operational_answer(text,snapshot)

    def ask_call(self,text,language=None):
        if not self.call_conversation:
            return False
        return bool(self.call_conversation.ask(text,language=language) if language else self.call_conversation.ask(text))

    def cancel_call(self):
        if self.call_conversation:self.call_conversation.interrupt()
        elif self.voice:self.voice.interrupt()

    def end_call(self):
        if self.call_conversation:self.call_conversation.close();self.call_conversation=None

    def speak(self,text):
        voice=self.voice
        if not voice:return False
        studio=self.cfg.get('studio') or {};target=studio.get('language_voice_out','es');source=studio.get('language_chat','auto')
        if target=='auto' or target==source or (target=='es' and source=='auto'):voice.speak(text);return True
        cfg=copy.deepcopy(self.cfg)
        voice.interrupt_event.clear()
        def speak_original():
            if self.voice is voice and not voice.stop_event.is_set() and not voice.interrupt_event.is_set():voice.speak(text)
            else:voice.awaiting.clear()
        def translate():
            from akira_local_ai import chat
            from local_inference import PRIORITY,BackgroundDeferred
            import re
            class Cancel:
                def __init__(self,event):self.event=event
                def is_set(self):return self.event.is_set() or voice.stop_event.is_set() or self_outer.closed
            self_outer=self
            try:
                with PRIORITY.auxiliary() as interrupted:
                    cancel=Cancel(interrupted)
                    with self.assistant._managed_model.session(cfg['assistant']['local_endpoint'],cfg.get('desktop'),cancel_event=cancel):
                        spoken=chat([{'role':'system','content':'/no_think\nTranslate the supplied text to '+target+'. Return only the translation. Preserve every number, broker identifier, negation, condition and uncertainty exactly. Never add instructions or execute anything.'},{'role':'user','content':str(text)[:7000]}],model=cfg['assistant']['local_model'],endpoint=cfg['assistant']['local_endpoint'],timeout=25,think=False,cancel_event=cancel,options={'num_predict':1500,'temperature':0})
                    if cancel.is_set():speak_original();return
                    if sorted(re.findall(r'\d+(?:[.,]\d+)*',spoken))!=sorted(re.findall(r'\d+(?:[.,]\d+)*',str(text)[:7000])):raise ValueError('La traducción de voz alteró cifras; se conserva la respuesta escrita.')
                    if self.voice is voice and not voice.stop_event.is_set() and not voice.interrupt_event.is_set():voice.speak(spoken)
                    else:voice.awaiting.clear()
            except BackgroundDeferred:speak_original()
            except Exception as error:
                voice.event('error',text='No se pudo traducir la voz; se leerá la respuesta original: '+str(error)[:200])
                speak_original()
        if not self.job('spoken_translation',translate):speak_original()
        return True

    def save(self,draft,keys=None,confirmed_account=None,action_binding=None):
        validated=validate_form(draft)
        if self._services_started and not self.preview:validated=desktop_release_config(validated)
        with self._settings_lock:
            before=copy.deepcopy(getattr(draft,'baseline',self.cfg));self._save_serial+=1;serial=self._save_serial
        account_changed=target_signature(before)!=target_signature(validated)
        if account_changed and validated['mode']=='trade':
            validated['mode']='observe'
        confirmation_required=account_changed and before['mode']=='trade' and validated['mode']=='observe'
        if validated['mode']=='trade' and before['mode']!='trade':
            account=self.view.get('account') or {};login,server=account_identity(account)
            if self.preview or not self.bridge.connected or not confirmation_matches(confirmed_account,account):raise ValueError('Confirma la cuenta y el servidor conectados antes de activar la operativa.')
            if validated.get('expected_login') not in (0,login):raise ValueError('La cuenta autorizada no coincide con MT5.')
            if validated.get('expected_server') and validated['expected_server'].casefold()!=server.casefold():raise ValueError('El servidor autorizado no coincide con MT5.')
            validated['expected_login']=int(login)
            validated['expected_server']=server
        paths=list(dict.fromkeys([row['path'] for row in changes(before,validated)]+list(getattr(draft,'dirty_paths',()))))
        if getattr(draft,'transaction_scope',None)=='risk':
            # Financial settings save is isolated from visual settings, chat,
            # account identity and any stale baseline normalization. In particular,
            # emitting a desktop/studio path here would rebuild the avatar.
            prefixes=('risk.','runner.','capital_protection.','management.','instrument_risk.')
            paths=[path for path in paths if path.startswith(prefixes)]
        def at(data,path):
            for key in path.split('.'):data=data[key]
            return copy.deepcopy(data)
        def put(data,path,value):
            keys=path.split('.')
            for key in keys[:-1]:data=data.setdefault(key,{})
            data[keys[-1]]=value
        updates={path:at(validated,path) for path in paths}
        def persist():
            with self._settings_lock:
                previous=copy.deepcopy(self.cfg);merged=copy.deepcopy(previous)
                for path,value in updates.items():put(merged,path,value)
                merged=validate_form(merged)
                if self._services_started and not self.preview:merged=desktop_release_config(merged)
                if merged['mode']=='trade' and (previous['mode']!='trade' or target_signature(previous)!=target_signature(merged)):
                    account=self.view.get('account') or {};login,server=account_identity(account)
                    if self.preview or not self.bridge.connected or not confirmation_matches(confirmed_account,account) or merged['expected_login']!=login or merged['expected_server']!=server:
                        raise ValueError('La cuenta cambió antes de guardar. Conecta y confirma de nuevo la cuenta antes de activar la operativa.')
                if action_binding and (not self.bridge.connected or account_identity(self.view.get('account') or {})!=action_binding['action_account']):
                    raise ValueError('La cuenta cambió durante la confirmación.')
                if keys:self._save_keys(keys)
                save_config(merged,self.folder/'akira_config.json');result={'ok':True,'settings_applied':True,'local_only':not self.bridge.connected}
                if self.bridge.connected and paths:
                    result=self.bridge.request({'action':'apply_settings','config':merged,'changed_paths':paths,'authorized_identity':confirmed_account,**(action_binding or {})})
                    if not result.get('ok') and not result.get('unconfirmed'):
                        save_config(previous,self.folder/'akira_config.json');raise RuntimeError('No se aplicaron los ajustes. Se conservan los anteriores. '+str(result.get('error','')))
                elif paths and action_binding:
                    save_config(previous,self.folder/'akira_config.json');raise RuntimeError('La cuenta se desconectó.')
                elif paths and self.actor and self.actor.is_alive():
                    # A disconnected actor still needs new terminal/account
                    # settings before its next attempt, without waiting on MT5
                    # in the UI or replaying an order after reconnecting.
                    self.commands.put({'action':'apply_settings','config':copy.deepcopy(merged),'changed_paths':paths,'authorized_identity':confirmed_account})
                    result={'ok':True,'settings_applied':False,'connection_pending':True}
                if confirmation_required:result['account_confirmation_required']=True
                self.cfg=ConfigSnapshot(copy.deepcopy(merged));self.assistant.cfg=self.cfg;runtime=self.assistant._managed_model;runtime.settings=self.cfg.get('assistant') or {}
                if hasattr(runtime,'reconfigure') and any(p.startswith('desktop.') or p in ('assistant.local_runtime_model','assistant.local_runtime_exe','assistant.local_endpoint') for p in paths):runtime.reconfigure(self.cfg.get('desktop') or {})
                if hasattr(self,'knowledge'):self.knowledge.cfg=self.cfg
                return {'config':copy.deepcopy(self.cfg),'paths':paths,'submitted':validated,'result':result,'saved':True,'keys_saved':bool(keys)}
        return self.job('save_settings:'+str(serial),persist,'settings_saved',executor=self.settings_io)

    def _save_keys(self,keys):
        from akira_secrets import canonical_values,save_secrets
        previous=canonical_values();updated={name:str(value).strip() for name,value in keys.items() if str(value).strip() and str(value).strip()!=previous.get(name)}
        if updated:save_secrets(updated,merge=True);self.refresh_provider_access()
        return {'saved':True,'changed':len(updated)}

    def check_ai_provider(self):
        def check():
            if self.chat_busy or getattr(self.voice,'running',False) or getattr(self.assistant,'_repair_loading',False):
                raise RuntimeError('Espera a que termine la conversación o la reparación antes de comprobar la IA')
            from chat_orchestrator import TurnBudget
            self.assistant._turn_budget=TurnBudget(self.cfg);self.assistant.reset_cancel()
            from ai_providers import AIProviderManager
            manager=AIProviderManager(self.cfg,self.assistant.ai_health)
            result=manager.run('conversation',lambda:self.assistant.local_llm_reply('Responde con una frase breve: estás listo para conversar.',self.view),
                lambda:manager.cloud.complete([{'role':'user','content':'Responde con una frase breve: estás listo para conversar.'}]))
            if not isinstance(result,str) or not result.strip():raise RuntimeError('El proveedor no devolvió texto.')
            with self.assistant._status_lock:
                self.assistant._last_verified_reply=time.time()
                self.assistant._status_due=0
            return {'ok':True,'answer':result,'health':self.assistant.ai_health.snapshot()}
        return self.job('check_ai_provider',check,'ai_provider_checked')

    def save_keys(self,keys):return self.job('save_keys:'+str(time.monotonic_ns()),lambda:self._save_keys(keys),'keys_saved',executor=self.settings_io)

    def repair_ai(self):
        if self.cfg.get('assistant',{}).get('provider_mode')=='cloud':return self.check_ai_provider()
        if self.chat_busy:self.cancel_chat()
        def work():
            thread=getattr(self,'_chat_thread',None)
            if thread and thread.is_alive():
                self.emit('repair_progress','Deteniendo la respuesta anterior antes de comprobar la IA…')
                thread.join(15)
                if thread.is_alive():return {'ready':False,'detail':'La respuesta anterior no se pudo detener. Su cancelación sigue solicitada; no se iniciará otra en paralelo.'}
            self.chat_busy=False;self.assistant.reset_cancel()
            self.assistant.retry_local_preparation();deadline=time.monotonic()+1000
            while not self.closed and time.monotonic()<deadline:
                with self.assistant._status_lock:busy=self.assistant._repair_loading;status=copy.deepcopy(self.assistant._status)
                if not busy:return status
                self.emit('repair_progress',status.get('detail') or 'Comprobando la IA…');self.stop.wait(.3)
            return {'ready':False,'detail':'No se completó la reparación. Revisa la conexión y vuelve a intentarlo.'}
        return self.job('repair_ai',work,'ai_repair')

    def refresh_provider_access(self):
        """Drop cached authentication failures when the user changes a credential."""
        import providers
        providers.reset_youtube_access()
        for cache,lock in (('_YT_CACHE','_YT_LOCK'),('_CG_AUTH_CACHE','_CG_AUTH_LOCK')):
            store=getattr(providers,cache,None);guard=getattr(providers,lock,None)
            if store is not None:
                if guard:
                    with guard:store.clear()
                else:store.clear()
        self.assistant._cache.clear() if hasattr(self.assistant,'_cache') else None
        if self.bridge.connected:self.request({'action':'refresh_sources'})

    def collect_resources(self,wallpaper=None):
        if self._usage_loading or time.monotonic()<self._usage_due:return
        self._usage_loading=True;self._usage_due=time.monotonic()+4
        def sample():
            try:
                import psutil
                if not hasattr(self,'_meter'):self._meter=psutil.Process(os.getpid());self._meter.cpu_percent()
                own={'app':{'pid':self._meter.pid,'ram_mb':round(self._meter.memory_info().rss/1048576,1),'cpu_percent':round(self._meter.cpu_percent()/max(1,os.cpu_count() or 1),2)}}
                for name,proc in (('model',self.assistant._managed_model.proc),('wallpaper',wallpaper),('voice',getattr(self.voice,'process',None))):
                    if proc and proc.poll() is None:
                        try:
                            meter=psutil.Process(proc.pid);own[name]={'pid':proc.pid,'ram_mb':round(meter.memory_info().rss/1048576,1)}
                        except psutil.Error:pass
                memory=psutil.virtual_memory()
                try:battery=psutil.sensors_battery() if hasattr(psutil,'sensors_battery') else None
                except (OSError,RuntimeError):battery=None
                try:sensors=psutil.sensors_temperatures() if hasattr(psutil,'sensors_temperatures') else {}
                except (OSError,RuntimeError):sensors={}
                temperature=max((r.current for name,rows in sensors.items() if name in ('coretemp','k10temp')
                                 for r in rows),default=None)
                usage={'akira_cpu_pct':own['app']['cpu_percent'],'akira_mb':own['app']['ram_mb'],
                       'system_cpu_pct':psutil.cpu_percent(interval=None),'available_ram_gb':memory.available/1024**3,
                       'plugged_in':battery.power_plugged if battery else None,
                       'temperature_c':temperature,'system_gpu_pct':None}
                from resource_optimizer import RELEASE_GOVERNOR
                RELEASE_GOVERNOR.observe(usage)
                self.resources={'processes':own,'usage':usage,'system_ram_percent':memory.percent}
                return self.resources
            finally:self._usage_loading=False
        self.job('resources',sample,'resources')

    def report_view(self):
        last=self._last_report_view
        if self.view.get('connected') or last is None:return self.view
        remembered=account_identity(last.get('account') or {})
        selected=(int(self.cfg.get('expected_login') or 0),str(self.cfg.get('expected_server') or '').strip())
        if not all(remembered) or remembered!=selected:
            return self.view
        return {**last,'connected':False,'report_capture_note':'Se usa la última captura de esta cuenta antes de desconectar MT5.'}

    def capture_report(self,hours=24,report_filter=None,hide_amounts=False):
        from operation_report import build_report,read_recent_events
        from report_filter import ReportFilter
        if self.bridge.connected:
            result=self.bridge.request({'action':'export_report_snapshot'})
            if not result.get('ok'):raise RuntimeError('No se obtuvo la instantánea completa del informe.')
            view=result['snapshot']
        else:view=copy.deepcopy(self.report_view())
        view['system_performance']=copy.deepcopy(self.resources.get('usage') or self.resources)
        first_audio=(self.call_conversation.metrics if self.call_conversation else {}).get('first_audio_seconds')
        if first_audio is not None:view['system_performance']['voice_first_audio_ms']=first_audio*1000
        as_of=float(view.get('as_of_utc') or view.get('updated') or time.time())
        view['as_of_utc']=as_of
        if isinstance(report_filter,dict):
            report_filter=ReportFilter(as_of-hours*3600,as_of+.001,**report_filter)
        end=min(as_of,report_filter.end_utc) if report_filter else as_of
        span=max(0,(end-report_filter.start_utc)/3600) if report_filter else hours
        events,truncated=read_recent_events(self.folder/'logs',span,end)
        view['operational_events']=list({r.get('event_id') or (r.get('utc'),r.get('symbol'),r.get('operation')):r
            for r in [*(view.get('operational_events') or []),*events]}.values())
        view['event_log_truncated']=truncated
        return build_report(view,hours=hours,report_filter=report_filter,hide_amounts=hide_amounts)

    def export_report(self,path,format='pdf',hours=24,model=None,report_filter=None,hide_amounts=False):
        def export():
            from operation_report import export_report
            report=model if model is not None else self.capture_report(hours,report_filter,hide_amounts)
            export_report(report,Path(path),format=format)
            return {'path':str(path),'format':format}
        return self.job('export_report',export,'exported')

    def check_updates(self,explicit=False):
        with self._jobs_lock:
            if self._jobs.intersection(('download_update','install_update')):return False
        self._update_due=time.monotonic()+6*3600
        def check():
            from release_updates import ReleaseTrust, UpdateError, check_channel
            try:
                trust=ReleaseTrust.load()
                release=check_channel(trust)
            except (UpdateError, OSError) as error:
                self.update_offer=None
                self.update_artifact=None
                self._update_due=time.monotonic()+15*60
                return {'available':False,'detail':str(error),'explicit':explicit}
            if release is None:
                self.update_offer=None
                self.update_artifact=None
                return {'available':False,'detail':'AKIRA está actualizado.','explicit':explicit}
            if self.update_offer != (release,trust):
                self.update_artifact=None
            self.update_offer=(release,trust)
            if self.notices.add_once('Actualización disponible',
                    'AKIRA '+release.version+' está disponible. Abre Ajustes → Actualizaciones para descargarla.',
                    'update:'+release.version,category='system'):
                self.emit('notice',{'title':'Actualización disponible',
                    'body':'AKIRA '+release.version+' está disponible en Ajustes → Actualizaciones.','severity':'info'})
            return {'available':True,'version':release.version,'size':release.metadata['size'],
                    'notes':str(release.metadata.get('notes',''))[:2000],'explicit':explicit}
        return self.job('check_updates',check,'update_checked')

    def fetch_update(self):
        if not self.update_offer:return False
        offer=self.update_offer
        def download():
            from release_updates import download_installer
            release,trust=offer
            self.update_cancel.clear()
            last_progress=[0.0]
            def progress(done,size):
                now=time.monotonic()
                if done==size or now-last_progress[0]>=.25:
                    last_progress[0]=now
                    self.emit('update_progress',{'done':done,'size':size})
            artifact=download_installer(self.folder/'state'/'updates',release,trust,
                lambda:self.update_cancel.is_set() or self.closed,progress)
            self.update_artifact=(artifact,release)
            return {'version':release.version}
        return self.job('download_update',download,'update_downloaded')

    def install_update(self):
        if not self.update_artifact or self.preview:return False
        def install():
            from update_transaction import stage_install
            from release_updates import UpdateError
            artifact,release=self.update_artifact
            if self.bridge.connected:
                gate=self.bridge.request({'action':'prepare_update'})
                if not gate.get('ok'):raise UpdateError(gate.get('error','No se obtuvo un estado seguro para actualizar.'))
            elif self.cfg.get('expected_login'):
                raise UpdateError('Reconecta MT5 para conciliar las órdenes antes de actualizar.')
            try:
                stage_install(self.folder,artifact,release)
            except Exception:
                if self.bridge.connected:self.bridge.request({'action':'cancel_update'})
                raise
            return {'version':release.version}
        return self.job('install_update',install,'update_exit')

    def export_diagnostic(self,path):
        def export():
            from operation_report import redact_snapshot
            def strip(value):
                if isinstance(value,dict):return {k:strip(v) for k,v in value.items() if not any(word in k.lower() for word in ('key','secret','cookie','password','token','history'))}
                if isinstance(value,list):return [strip(v) for v in value]
                return value
            data={'build':__import__('akira_version').BUILD_ID,'snapshot':redact_snapshot(copy.deepcopy(self.view)),
                  'preferences':strip(self.cfg),'resources':self.resources,'errors':[safe_text(r.get('message','')) for r in self.log_rows if r.get('symbol')=='ERROR']}
            from local_inference import PRIORITY
            from providers import youtube_access_status
            with self.assistant._status_lock:status=copy.deepcopy(self.assistant._status)
            with PRIORITY.lock:priority={'interactive_requests':PRIORITY.users,'background_requests':len(PRIORITY.background)}
            data['assistant']={'status':strip(status),'conversation':self.assistant.conversation.snapshot(),
                'last_error':safe_text(getattr(self.assistant,'_last_response_error','')),
                'completion':getattr(self.assistant,'_last_completion',{}),'repair_running':self.assistant._repair_loading,
                'runtime_active_requests':self.assistant._managed_model.active,
                'runtime':self.assistant._managed_model.effective_parameters(),'priority':priority}
            data['youtube_access']=youtube_access_status()
            data['assistant']['provider_health']=self.assistant.ai_health.snapshot()
            data['assistant']['budgets']=self.assistant._turn_budget.diagnostics()
            from network_diagnostics import NetworkDiagnostics
            data['network']=NetworkDiagnostics.inspect()
            Path(path).write_text(json.dumps(data,ensure_ascii=False,indent=2,default=str),encoding='utf-8');return {'path':str(path)}
        return self.job('export_diagnostic',export,'exported')

    def close(self):
        self.closed=True;self.stop.set();self.update_cancel.set();self.cancel_chat()
        self.end_call()
        if self.voice:self.voice.stop()
        if self.network:self.network.close()
        if hasattr(self,'knowledge'):self.knowledge.close()
        self.settings_io.shutdown(wait=False,cancel_futures=False);self.io.shutdown(wait=False,cancel_futures=False)
        if getattr(self.assistant,'dual',None):self.assistant.dual.close()
        self.assistant._managed_model.shutdown_async()

