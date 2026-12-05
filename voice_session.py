"""Explicit local voice sessions. Capture, recognition and speech never run in Tk/MT5."""
from pathlib import Path
import hashlib,json,os,queue,re,shutil,subprocess,sys,tempfile,threading,time,uuid,wave

PIPER_CATALOG='https://huggingface.co/rhasspy/piper-voices/resolve/main/voices.json'
PIPER_ROOT='https://huggingface.co/rhasspy/piper-voices/resolve/main/'
_STT_LOCK=threading.Lock();_STT_KEY=None;_STT_MODEL=None

def recognition_model(root,name):
 global _STT_KEY,_STT_MODEL
 key=(str(Path(root).resolve()),name)
 with _STT_LOCK:
  if _STT_KEY!=key or _STT_MODEL is None:
   from faster_whisper import WhisperModel
   from resource_optimizer import desktop_hardware
   hw=desktop_hardware();threads=1 if 0<hw.get('ram_gb',0)<=9 and not hw.get('dedicated_gpu') else 2
   bundled=Path(sys.executable).parent/'speech_models'/name
   source=str(bundled) if getattr(sys,'frozen',False) and (bundled/'model.bin').is_file() else name
   model=WhisperModel(source,device='cpu',compute_type='int8',cpu_threads=threads,num_workers=1,download_root=str(Path(root)/'state'/'speech_models'))
   _STT_MODEL=model;_STT_KEY=key
  return _STT_MODEL

def transcribe_with_recovery(model,audio,language='es',beam_size=1,vad_filter=True,on_language=None):
 """Recover truncated or low-confidence speech before sending it to the assistant."""
 def decode(beam,vad):
  segments,info=model.transcribe(audio,language=language,beam_size=beam,
                                 vad_filter=vad,condition_on_previous_text=False)
  if language is None and (getattr(info,'language_probability',0) or 0)<.60:
   return '',None,None
  segments=[row for row in segments if row.text.strip() and getattr(row,'no_speech_prob',0)<.80]
  text=' '.join(row.text.strip() for row in segments)[:1500]
  scores=[row.avg_logprob for row in segments if getattr(row,'avg_logprob',None) is not None]
  return text,getattr(info,'language',None) or language,min(scores) if scores else None

 chosen=first=decode(beam_size,vad_filter)
 text,_,score=first
 if not text and vad_filter and 8000<=len(audio)<32000:
  # Capture already gated on voice energy. Whisper's VAD can still cut an
  # entire short utterance, a common case for questions like "¿Me oyes?".
  chosen=decode(beam_size,False)
 elif not (beam_size>=5 and not vad_filter):
  words=re.findall(r'\w+',text.casefold())
  low_confidence=score is not None and score<-.85 and len(words)>=3
  if (len(audio)>=32000 and len(words)<4) or (len(audio)>=20000 and low_confidence):
   second=decode(max(5,beam_size),False)
   improved=re.findall(r'\w+',second[0].casefold())
   longer_fragment=len(improved)>len(words) and ' '.join(words) in ' '.join(improved)
   better_score=low_confidence and second[2] is not None and second[2]>=score+.18
   shared=len(set(words)&set(improved))>=2 and first[1]==second[1]
   if improved and (longer_fragment or (better_score and shared)):
    chosen=second
 text,detected,_=chosen
 if text and on_language:
  on_language(detected)
 return text

def audio_inventory(sd=None):
 if sd is None:
  import sounddevice as sd
 apis=list(sd.query_hostapis())
 routes={'inputs':[],'outputs':[]}
 for index,device in enumerate(sd.query_devices()):
  api=apis[device['hostapi']]['name']
  for kind in ('input','output'):
   channels=int(device.get(f'max_{kind}_channels',0))
   if not channels:continue
   name=str(device['name'])
   identity=json.dumps([kind,api,name,channels],ensure_ascii=False)
   key='portaudio:'+hashlib.sha256(identity.encode()).hexdigest()[:24]
   routes[kind+'s'].append({'id':index,'key':key,'name':f'{name} · {api}',
                            'api':api})
 for items in routes.values():
  for item in items:
   item['ambiguous']=sum(other['key']==item['key'] for other in items)>1
  items.sort(key=lambda item:('wasapi' not in item['api'].casefold(),item['name'].casefold()))
 return routes

def audio_endpoint(sd,stored,kind):
 """Resolve persisted metadata on each open. Old numeric settings remain readable."""
 if stored in (None,-1,''):
  # WASAPI follows the Windows default endpoint, independently of legacy MME.
  try:
   api=next(row for row in sd.query_hostapis() if 'wasapi' in row['name'].casefold())
   default_index=int(api['default_'+kind+'_device'])
   if default_index>=0:return default_index
  except (AttributeError,KeyError,StopIteration,TypeError,ValueError):
   pass
  return None
 if isinstance(stored,int) and not isinstance(stored,bool):return stored
 candidates=[row for row in audio_inventory(sd)[kind+'s'] if row['key']==stored]
 if len(candidates)!=1:
  raise RuntimeError('El dispositivo seleccionado no está disponible o tiene un nombre duplicado. Elige otro dispositivo.')
 return candidates[0]['id']

def audio_device_name(sd,device,kind):
 try:info=sd.query_devices(device,kind)
 except (AttributeError,ValueError):info={}
 return str(info.get('name') or ('Predeterminado de Windows' if device is None else device))

def voice_matches_language(row,language):
 """Keep Windows voices selectable even when SAPI reports numeric locales."""
 language=str(language or 'auto').split('-')[0].split('_')[0].lower()
 if language in ('auto','') or row.get('engine')=='system':return True
 code=str(row.get('language') or '').lower().replace('_','-')
 return code.split('-')[0]==language or language=='es' and any(x in code for x in ('spanish','español'))

def voice_files_available(folder,files,metadata):
 try:
  for relative in files:
   target=folder/Path(relative).name;size=target.stat().st_size
   expected=(metadata.get(relative) or {}).get('size_bytes')
   if size<=0 or expected and size!=int(expected):return False
   if relative.endswith('.onnx.json') and not isinstance(json.loads(target.read_text(encoding='utf-8')),dict):return False
  return any(p.endswith('.onnx') for p in files) and any(p.endswith('.onnx.json') for p in files)
 except (OSError,ValueError,UnicodeError):return False

def voice_inventory(root,include_online=False):
 root=Path(root);folder=root/'state'/'voices';folder.mkdir(parents=True,exist_ok=True);rows=[]
 engine=None;com=None;com_initialized=False
 try:
  # Inventory runs on a pooled worker, which may not have a COM apartment.
  if sys.platform=='win32':
   import pythoncom as com
   com.CoInitialize();com_initialized=True
  import pyttsx3
  engine=pyttsx3.init()
  for v in engine.getProperty('voices'):
   rows.append({'id':'system:'+str(v.id),'name':str(v.name),'engine':'system','installed':True,'language':str(getattr(v,'languages',[])),'gender':str(getattr(v,'gender','') or 'sin especificar')})
 except Exception:pass
 finally:
  if engine is not None:
   try:engine.stop()
   except Exception:pass
   del engine
  if com_initialized:
   try:com.CoUninitialize()
   except Exception:pass
 bundled=Path(sys.executable).parent/'voices'/'es_ES-davefx-medium.onnx'
 if getattr(sys,'frozen',False) and bundled.is_file() and bundled.with_suffix('.onnx.json').is_file():
  rows.append({'id':'bundled:es_ES-davefx','name':'Español · DaveFX · incluida','engine':'piper','installed':True,'language':'es_ES','model':str(bundled),'speaker':0,'files':[]})
 catalog=folder/'catalog.json';data={}
 try:data=json.loads(catalog.read_text(encoding='utf-8'))
 except (OSError,ValueError):pass
 if include_online:
  from network_tls import urlopen
  with urlopen(PIPER_CATALOG,timeout=8) as response:
   raw=response.read(2000001)
   if len(raw)>2000000:raise ValueError('Catálogo de voces demasiado grande')
   data=json.loads(raw)
  tmp=catalog.with_suffix('.tmp');tmp.write_text(json.dumps(data),encoding='utf-8');tmp.replace(catalog)
 for key,v in data.items():
  # Retain only model and configuration paths belonging to the official catalog.
  files=[p for p in v.get('files',{}) if str(p).endswith(('.onnx','.onnx.json')) and '..' not in str(p).split('/') and not str(p).startswith('/')]
  model=next((p for p in files if p.endswith('.onnx')),None)
  if not model:continue
  local=folder/Path(model).name
  speakers=v.get('speaker_id_map') or {'voz':0}
  language=v.get('language') or {};language_name=language.get('name_native') or language.get('name_english') or language.get('code') or 'Sin idioma'
  display_name=language_name+' · '+str(v.get('name') or key.rsplit('-',1)[0])+' · '+{'low':'Básica','x_low':'Compacta','medium':'Media','high':'Alta'}.get(v.get('quality'),'')
  installed=voice_files_available(folder,files,v.get('files') or {})
  for name,speaker in speakers.items():
   rows.append({'id':'piper:'+key+':'+str(speaker),'name':display_name+(' · '+str(name) if len(speakers)>1 else ''),'engine':'piper','installed':installed,
    'language':(v.get('language') or {}).get('code',''),'model':str(local),'files':files,'file_metadata':v.get('files',{}),'speaker':int(speaker),'license_url':PIPER_ROOT+str(Path(model).parent.as_posix())+'/MODEL_CARD','license':'Licencia y características en la ficha del modelo; no se inventan edad o género'})
 return sorted(rows,key=lambda r:(not r['id'].startswith('bundled:'),not bool(re.search(r'(?i)(?:^es(?:[_-]|$)|spanish|español)',r.get('language',''))),not r.get('installed'),r.get('engine')!='system',r.get('name','')))

def install_voice(root,row,progress=lambda x:None,cancel=None,byte_progress=None):
 if row.get('engine')!='piper':return
 from network_tls import urlopen
 folder=Path(root)/'state'/'voices';folder.mkdir(parents=True,exist_ok=True)
 # Validate the complete model/config pair before replacing any installed file.
 with tempfile.TemporaryDirectory(prefix='install_',dir=folder) as staging:
  staging=Path(staging);pending=[];committed=[]
  for relative in row['files']:
   if cancel and cancel.is_set():raise RuntimeError('Descarga cancelada')
   if '..' in relative.split('/') or relative.startswith('/') or not relative.endswith(('.onnx','.onnx.json')):raise ValueError('Ruta de voz inválida')
   target=folder/Path(relative).name;temporary=staging/target.name
   if any(target==p[0] for p in pending):raise ValueError('Archivo de voz repetido')
   progress('Descargando '+target.name)
   digest=hashlib.md5();metadata=(row.get('file_metadata') or {}).get(relative,{})
   last_progress=0.0
   with urlopen(PIPER_ROOT+relative,timeout=12) as response,temporary.open('wb') as stream:
    total=0
    while True:
     if cancel and cancel.is_set():raise RuntimeError('Descarga cancelada')
     chunk=response.read(262144)
     if not chunk:break
     total+=len(chunk)
     if total>180000000:raise ValueError('Modelo de voz supera el tamaño permitido')
     stream.write(chunk)
     digest.update(chunk)
     now=time.monotonic()
     if byte_progress and now-last_progress>=.25:
      byte_progress(target.name,total,int(metadata.get('size_bytes') or 0));last_progress=now
   if not total:raise ValueError('Modelo de voz vacío')
   expected=metadata.get('md5_digest')
   if expected and digest.hexdigest()!=expected:raise ValueError('La descarga no coincide con la integridad publicada del modelo')
   if metadata.get('size_bytes') and total!=int(metadata['size_bytes']):raise ValueError('Descarga incompleta de la voz')
   if relative.endswith('.onnx.json'):
    try:configuration=json.loads(temporary.read_text(encoding='utf-8'))
    except (ValueError,UnicodeError):raise ValueError('Configuración de voz inválida')
    if not isinstance(configuration,dict):raise ValueError('Configuración de voz inválida')
   pending.append((target,temporary))
   if byte_progress:byte_progress(target.name,total,int(metadata.get('size_bytes') or total))
  if cancel and cancel.is_set():raise RuntimeError('Descarga cancelada')
  try:
   for target,temporary in pending:
    backup=staging/(target.name+'.previous')
    if target.exists():target.replace(backup)
    committed.append((target,backup));temporary.replace(target)
  except Exception:
   for target,backup in reversed(committed):
    target.unlink(missing_ok=True)
    if backup.exists():backup.replace(target)
   raise

def unique_voice_models(rows):
 """Several speakers can use the same model; download that pair only once."""
 models={}
 for row in rows:
  if row.get('engine')!='piper':continue
  files=tuple(sorted(set(row.get('files') or [])))
  if not any(p.endswith('.onnx') for p in files) or not any(p.endswith('.onnx.json') for p in files):continue
  models.setdefault(files,dict(row))
 return list(models.values())

def voice_pair_valid(root,row,cancel=None):
 folder=Path(root)/'state/voices'
 try:
  for relative in row['files']:
   target=folder/Path(relative).name;metadata=(row.get('file_metadata') or {}).get(relative,{})
   size=target.stat().st_size
   if size<=0 or metadata.get('size_bytes') and size!=int(metadata['size_bytes']):return False
   if relative.endswith('.onnx.json'):
    if not isinstance(json.loads(target.read_text(encoding='utf-8')),dict):return False
   expected=metadata.get('md5_digest')
   if expected:
    digest=hashlib.md5()
    with target.open('rb') as stream:
     while True:
      if cancel and cancel.is_set():return False
      chunk=stream.read(262144)
      if not chunk:break
      digest.update(chunk)
    if digest.hexdigest()!=expected:return False
  return True
 except (OSError,ValueError,UnicodeError,KeyError):return False

def install_all_voices(root,rows,emit=lambda event:None,cancel=None):
 """Bounded, sequential I/O. Failures do not erase complete installed pairs."""
 root=Path(root);folder=root/'state/voices';folder.mkdir(parents=True,exist_ok=True)
 models=unique_voice_models(rows)
 sizes=[sum(int((r.get('file_metadata') or {}).get(p,{}).get('size_bytes') or 0) for p in r['files']) for r in models]
 state={'state':'downloading','models_total':len(models),'models_done':0,'downloaded':0,
  'skipped':0,'failed':0,'errors':[],'bytes_total':sum(sizes),'bytes_done':0,
  'voices_total':sum(1 for r in rows if r.get('engine')=='piper'),'current':'','file_bytes':0,'file_total':0}
 emit(dict(state))
 for index,row in enumerate(models):
  if cancel and cancel.is_set():state['state']='cancelled';break
  state.update(current=row['name'],file_bytes=0,file_total=0);emit(dict(state))
  if voice_pair_valid(root,row,cancel):
   state['skipped']+=1
  else:
   try:
    if cancel and cancel.is_set():state['state']='cancelled';break
    required=max(sizes[index],180000000 if not sizes[index] else 0)+536870912
    if shutil.disk_usage(folder).free<required:raise OSError('Espacio insuficiente para el siguiente modelo de voz')
    def bytes_event(filename,done,total):
     state.update(current=row['name']+' · '+filename,file_bytes=done,file_total=total);emit(dict(state))
    install_voice(root,row,cancel=cancel,byte_progress=bytes_event)
    state['downloaded']+=1
   except Exception as exc:
    if cancel and cancel.is_set():state['state']='cancelled';break
    state['failed']+=1;state['errors'].append({'voice':row['name'],'error':str(exc)[:200]})
    if isinstance(exc,OSError) and 'Espacio insuficiente' in str(exc):state['state']='disk_full';emit(dict(state));break
  state['models_done']+=1;state['bytes_done']+=sizes[index];emit(dict(state))
 if state['state']=='downloading':state['state']='partial' if state['failed'] else 'complete'
 if not models:state['state']='empty'
 emit(dict(state));return state

class VoiceDownloadBatch:
 """One job per window owner; cancellation is separate from ending a call."""
 def __init__(self,root,emit,application_stop=None):
  self.root=Path(root);self.emit=emit;self.application_stop=application_stop
  self.cancel_event=threading.Event();self.job_id=uuid.uuid4().hex;self.thread=None;self.active=False
 def is_set(self):return self.cancel_event.is_set() or bool(self.application_stop and self.application_stop.is_set())
 def cancel(self):self.cancel_event.set()
 def start(self):
  if self.thread is not None:return False
  self.active=True
  self.thread=threading.Thread(target=self._run,name='AkiraAllVoices',daemon=True)
  self.thread.start();return True
 def _emit(self,state):self.emit({'job_id':self.job_id,**state})
 def _run(self):
  try:
   if self.is_set():self._emit({'state':'cancelled','finished':True});return
   self._emit({'state':'catalog','current':'Consultando el catálogo de voces…'})
   try:rows=voice_inventory(self.root,include_online=True)
   except Exception:
    rows=voice_inventory(self.root,include_online=False)
    if not unique_voice_models(rows):raise RuntimeError('No se pudo obtener el catálogo. Reintenta con conexión a Internet.')
   result=install_all_voices(self.root,rows,self._emit,self)
   self._emit({**result,'finished':True,'rows':rows})
  except Exception as exc:self._emit({'state':'error','finished':True,'error':str(exc)[:240]})
  finally:self.active=False

def clean_speech(text):
 text=re.sub(r'\[([^\]]+)\]\(https?://[^)]+\)',r'\1',str(text))
 return re.sub(r'https?://\S+','fuente consultada',text).replace('★','').replace('☆','')[:4000]

def playback_format(sd,device,rate,channels,dtype):
 """Negotiate the selected output, including Bluetooth devices requiring 48 kHz."""
 info=sd.query_devices(device,'output')
 maximum=int(info.get('max_output_channels',0))
 if maximum<1:raise RuntimeError('La salida seleccionada no puede reproducir audio.')
 native=int(info.get('default_samplerate') or rate)
 candidates=[(rate,channels),(native,channels),(native,min(2,maximum)),(native,1)]
 for chosen_rate,chosen_channels in dict.fromkeys(candidates):
  if chosen_channels>maximum:continue
  try:sd.check_output_settings(device=device,samplerate=chosen_rate,channels=chosen_channels,dtype=dtype)
  except Exception:continue
  return chosen_rate,chosen_channels
 raise RuntimeError('La salida seleccionada no acepta audio. Comprueba el dispositivo de Windows y prueba la voz.')

def convert_playback(raw,dtype,source_rate,target_rate,source_channels,target_channels):
 import numpy as np
 samples=np.frombuffer(raw,dtype=dtype).reshape((-1,source_channels)).astype('float64')
 if target_channels!=source_channels:
  samples=samples.mean(axis=1,keepdims=True)
  if target_channels>1:samples=np.repeat(samples,target_channels,axis=1)
 if source_rate!=target_rate and len(samples):
  count=max(1,round(len(samples)*target_rate/source_rate))
  positions=np.arange(count)*source_rate/target_rate
  samples=np.stack([np.interp(positions,np.arange(len(samples)),samples[:,c]) for c in range(samples.shape[1])],axis=1)
 limit=np.iinfo(dtype)
 return np.clip(np.rint(samples),limit.min,limit.max).astype(dtype).tobytes()

def render_speech(data,cache=None):
 voice=data['voice'];path=data['path'];text=clean_speech(data['text']);cache={} if cache is None else cache
 if voice['engine']=='piper':
  from piper import PiperVoice,SynthesisConfig
  from piper.config import PiperConfig
  import onnxruntime as ort
  key=voice['model']
  if key not in cache:
   # Piper's default ONNX session creates a pool across all physical cores.
   # Reserve the CPU for recognition, language generation and the MT5 actor.
   options=ort.SessionOptions();options.intra_op_num_threads=1;options.inter_op_num_threads=1
   options.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
   options.add_session_config_entry('session.intra_op.allow_spinning','0')
   options.add_session_config_entry('session.inter_op.allow_spinning','0')
   config=PiperConfig.from_dict(json.loads(Path(key+'.json').read_text(encoding='utf-8')))
   cache.clear();cache[key]=PiperVoice(session=ort.InferenceSession(key,sess_options=options,providers=['CPUExecutionProvider']),config=config)
  model=cache[key]
  config=SynthesisConfig(speaker_id=voice.get('speaker',0),length_scale=180/max(80,min(300,int(data.get('rate',180)))),volume=max(0,min(1,float(data.get('volume',.8)))))
  with wave.open(path,'wb') as wav:model.synthesize_wav(text,wav,syn_config=config)
 else:
  import pyttsx3
  engine=pyttsx3.init();engine.setProperty('voice',voice['id'].removeprefix('system:'));engine.setProperty('rate',int(data.get('rate',180)));engine.setProperty('volume',float(data.get('volume',.8)))
  engine.save_to_file(text,path);engine.runAndWait();engine.stop()

def speech_worker(request_path):render_speech(json.loads(Path(request_path).read_text(encoding='utf-8')))

def speech_server(folder):
 """Private file IPC also works in PyInstaller's windowed build (no stdio)."""
 import psutil
 folder=Path(folder);parent=psutil.Process(int((folder/'parent.pid').read_text()));cache={}
 request=folder/'request.json';response=folder/'response.json';last=time.monotonic()
 while folder.is_dir() and parent.is_running() and time.monotonic()-last<120:
  if not request.exists():time.sleep(.025);continue
  try:
   data=json.loads(request.read_text(encoding='utf-8'));request.unlink();last=time.monotonic()
   render_speech(data['payload'],cache);result={'id':data['id'],'ok':True}
  except Exception as error:result={'id':locals().get('data',{}).get('id'),'ok':False,'error':str(error)[:200]}
  temporary=response.with_suffix('.tmp');temporary.write_text(json.dumps(result),encoding='utf-8');temporary.replace(response)

class SpeechServer:
 """One owned synthesizer per call; reuse the voice model between sentences."""
 def __init__(self,command=None):self.proc=None;self.folder=None;self.command=command
 def start(self):
  if self.proc and self.proc.poll() is None:return
  self.close();self.folder=tempfile.TemporaryDirectory(prefix='akira_speech_')
  (Path(self.folder.name)/'parent.pid').write_text(str(os.getpid()))
  args=[sys.executable,'--speech-server',self.folder.name] if getattr(sys,'frozen',False) else [sys.executable,str(Path(__file__).with_name('Akira.py')),'--speech-server',self.folder.name]
  if self.command:args=[*self.command,'--speech-server',self.folder.name]
  self.proc=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 def render(self,data,cancel):
  self.start();proc=self.proc;folder=Path(self.folder.name);request_id=uuid.uuid4().hex
  response=folder/'response.json';response.unlink(missing_ok=True)
  temporary=folder/'request.tmp';temporary.write_text(json.dumps({'id':request_id,'payload':data}),encoding='utf-8');temporary.replace(folder/'request.json')
  deadline=time.monotonic()+35
  while time.monotonic()<deadline:
   if cancel():self.close();raise RuntimeError('Reproducción interrumpida')
   if proc.poll() is not None:raise RuntimeError('El sintetizador se cerró')
   if not response.is_file():time.sleep(.025);continue
   result=json.loads(response.read_text(encoding='utf-8'));response.unlink()
   if result.get('id')!=request_id:continue
   if not result.get('ok'):raise RuntimeError(result.get('error','Fallo de síntesis'))
   return
  self.close();raise TimeoutError('La voz tardó demasiado')
 def close(self):
  proc=self.proc;folder=self.folder;self.proc=None;self.folder=None
  if not proc:
   if folder:folder.cleanup()
   return
  if proc.poll() is None:
   try:proc.terminate()
   except OSError:pass
  def reap():
   try:proc.wait(timeout=2)
   except subprocess.TimeoutExpired:
    try:proc.kill();proc.wait(timeout=2)
    except (OSError,subprocess.TimeoutExpired):pass
   if folder:
    try:folder.cleanup()
    except OSError:pass
  threading.Thread(target=reap,name='AkiraSpeechCleanup',daemon=True).start()

class PlaybackEcho:
 """Compare microphone blocks with recent speaker samples before accepting a turn."""
 def __init__(self):
  from collections import deque
  self.blocks=deque(maxlen=16)
  self.lock=threading.Lock()
  self.candidate=[]

 def remember(self,raw,dtype,rate,channels):
  import numpy as np
  samples=np.frombuffer(raw,dtype=dtype).reshape(-1,channels).mean(axis=1)
  samples/=float(2**(np.dtype(dtype).itemsize*8-1))
  if len(samples)<4:return
  ref=np.interp(np.arange(0,len(samples),rate/4000),np.arange(len(samples)),samples).astype('float32')
  with self.lock:self.blocks.append(ref)

 def interruption(self,chunk):
  import numpy as np
  # Alignment handles device buffering and either acoustic polarity.
  probe=chunk[::4]-chunk[::4].mean()
  power=float(np.dot(probe,probe))
  with self.lock:blocks=tuple(self.blocks)
  if not blocks:return []
  ref=np.concatenate(blocks)
  if power < len(probe)*.018**2 or len(ref)<len(probe):
   self.candidate.clear();return []
  corr=np.correlate(ref,probe,'valid')
  summed=np.r_[0.,np.cumsum(ref,dtype=np.float64)]
  energy=np.r_[0.,np.cumsum(ref*ref,dtype=np.float64)]
  n=len(probe)
  windows=np.maximum(energy[n:]-energy[:-n]-(summed[n:]-summed[:-n])**2/n,1e-9)
  explained=min(1.,float(np.max(corr*corr/windows))/power)
  if explained>.55 or power*(1-explained)<len(probe)*.018**2:
   self.candidate.clear();return []
  self.candidate.append(chunk)
  if len(self.candidate)<2:return []
  accepted=self.candidate
  self.candidate=[]
  return accepted


class VoiceSession:
 def __init__(self,root,emit,options,voice):
  self.root=Path(root);self.emit=emit;self.options=dict(options);self.voice=dict(voice);self.response_voice=None
  self.session_id=uuid.uuid4().hex
  self.stop_event=threading.Event();self.paused=threading.Event();self.awaiting=threading.Event();self.speaking=threading.Event();self.interrupt_event=threading.Event()
  self.audio=queue.Queue(maxsize=120);self.started=False;self.stream=None;self.process=None
  self.last_text='';self.samples=[];self._threads=[];self._revision=0
  self.speech_chunks=queue.Queue(maxsize=32);self._response_streaming=threading.Event();self._speech_queue_thread=None;self._speech_server=None;self._speech_epoch=0
  self._speech_queue_lock=threading.Lock()
  self.last_error='';self._speech_pending=0
  self._input_changed=threading.Event()
  self._echo=PlaybackEcho();self._playing_audio=threading.Event();self.on_barge_in=None
 def configure_audio(self,*,input_device,output_device,language,rate,volume,voice=None):
  previous_input=self.options.get('input_device')
  previous_language=self.options.get('language','es')
  previous_output=self.options.get('output_device')
  self.options.update(input_device=input_device,output_device=output_device,
                      language=language,rate=rate,volume=volume)
  if voice is not None:self.voice=dict(voice)
  if previous_input!=input_device or language!=previous_language:
   self._revision+=1
   self._drain()
  if previous_input!=input_device:self._input_changed.set()
  if previous_output!=output_device and self.speaking.is_set():
   self.interrupt()
   self.event('state',text='Salida cambiada. Vuelve a hablar para escuchar la respuesta en el nuevo dispositivo.')
 def event(self,kind,**data):
  if kind=='error':self.last_error=str(data.get('text',''))
  elif kind in ('turn_started','playback_start'):self.last_error=''
  self.emit({'kind':kind,'session_id':self.session_id,**data})
 def start(self):
  if self.started:return
  self.started=True;self.event('state',text='Preparando reconocimiento. El modelo se instala una vez; todavía no grabo.')
  thread=threading.Thread(target=self._run,name='AkiraVoice',daemon=True);self._threads.append(thread);thread.start()
 def pause(self):
  self.paused.set();self._revision+=1;self._drain();self.event('state',text='Micrófono silenciado · puedes reanudar o finalizar')
 def resume(self):
  self._revision+=1;self._drain();self.paused.clear()
  if self.awaiting.is_set() or self.speaking.is_set():
   self.event('state',text='El micrófono se reanudará al terminar la respuesta')
  else:
   self.event('state',text='Reanudando micrófono…')
 def cancel_message(self):
  self._revision+=1;self._drain();self.awaiting.clear();self.last_text='';self.event('partial',text='');self.event('state',text='Mensaje cancelado · Escuchando')
 def submit_message(self):
  self.awaiting.set();self._revision+=1;self._drain();self.event('state',text='Procesando tu mensaje')
 def _drain(self):
  self._barge_prefix=[]
  self._echo.candidate=[]
  while True:
   try:self.audio.get_nowait()
   except queue.Empty:break
  self.samples=[]
 def stop(self):
  self.stop_event.set();self.interrupt();self._drain()
  self._input_changed.set();self.last_text=''
  if self._speech_server:self._speech_server.close()
  if self.stream:
   try:self.stream.abort()
   except Exception:pass
  self.event('state',text='Llamada finalizada · Micrófono desactivado')
 def interrupt(self):
  with self._speech_queue_lock:
   self._speech_epoch+=1;self._response_streaming.clear();self._speech_pending=0
   while True:
    try:self.speech_chunks.get_nowait()
    except queue.Empty:break
  if self._speech_server:self._speech_server.close()
  self.interrupt_event.set()
  if self.process and self.process.poll() is None:
   try:self.process.terminate()
   except OSError:pass
  self.awaiting.clear()
 def start_response(self):
  self.response_voice=None
  self.interrupt_event.clear();self._response_streaming.set();self.awaiting.set();self.event('turn_started');self.event('state',text='Pensando la respuesta…')
 def finish_response(self):
  self._response_streaming.clear()
  with self._speech_queue_lock:
   if not self._speech_pending and not self.speaking.is_set():self.awaiting.clear();self.event('state',text='Escuchando')
 def enqueue_speech(self,text):
  if self.stop_event.is_set() or self.interrupt_event.is_set():return
  try:
   with self._speech_queue_lock:
    self.speech_chunks.put_nowait((self._speech_epoch,str(text)));self._speech_pending+=1
  except queue.Full:self.event('error',text='Respuesta de voz demasiado larga');return
  def work():
   while not self.stop_event.is_set():
    try:epoch,piece=self.speech_chunks.get(timeout=.2)
    except queue.Empty:
     continue
    try:
     if epoch!=self._speech_epoch:continue
     while self.speaking.is_set() and not self.stop_event.is_set() and epoch==self._speech_epoch:self.stop_event.wait(.03)
     if epoch!=self._speech_epoch or self.stop_event.is_set():continue
     self.speak(piece,expected_epoch=epoch)
     while self.speaking.is_set() and not self.stop_event.is_set():self.stop_event.wait(.03)
    finally:
     with self._speech_queue_lock:
      if epoch==self._speech_epoch:self._speech_pending=max(0,self._speech_pending-1)
      if not self._speech_pending and not self._response_streaming.is_set() and not self.speaking.is_set():self.awaiting.clear()
   if not self._response_streaming.is_set() and not self.speaking.is_set():self.awaiting.clear()
  with self._speech_queue_lock:
   if self._speech_queue_thread and self._speech_queue_thread.is_alive():return
   self._speech_queue_thread=threading.Thread(target=work,name='AkiraSpokenSentences',daemon=True);self._speech_queue_thread.start()
 def _run(self):
  started=time.monotonic()
  try:
   import numpy as np,sounddevice as sd
   model_name=str(self.options.get('model','tiny'))
   if model_name not in ('tiny','base','small'):model_name='tiny'
   if self.options.get('streaming_call') and not self.stop_event.is_set():
    # Start the owned speech worker while recognition is loading, rather than
    # paying the process startup cost after the first answer sentence.
    with self._speech_queue_lock:
     if not self.stop_event.is_set() and self._speech_server is None:
      self._speech_server=SpeechServer()
      try:self._speech_server.start()
      except OSError:self._speech_server.close()
   self.event('state',text='Preparando reconocimiento. La primera vez puede necesitar Internet para descargar el modelo.')
   model=recognition_model(self.root,model_name)
   if self.stop_event.is_set():return
   reader=threading.Thread(target=self._capture,args=(sd,),name='AkiraMicrophone',daemon=True);self._threads.append(reader);reader.start()
   active=[];silence=0;partial_due=0;epoch=self._revision
   while not self.stop_event.is_set():
    try:chunk=self.audio.get(timeout=.25)
    except queue.Empty:continue
    if epoch!=self._revision:active=[];silence=0;epoch=self._revision
    if self.paused.is_set() or self.awaiting.is_set() or self.speaking.is_set():active=[];silence=0;continue
    power=float(np.sqrt(np.mean(chunk*chunk)));voiced=power>=.008
    if not active and not voiced:continue
    active.append(chunk);silence=0 if voiced else silence+1
    now=time.monotonic()
    final=(silence>=int(self.options.get('silence_chunks',5)) and len(active)>=5) or len(active)>=150
    if self.options.get('streaming_call') and not final:continue
    if not final and (len(active)<10 or now<partial_due):continue
    self.event('state',text='Transcribiendo' if final else 'Escuchando · transcripción en directo')
    revision=self._revision;audio=np.concatenate(active[-150:])
    detected=[]
    text=transcribe_with_recovery(model,audio,language=self.options.get('language','es'),beam_size=1,
                                  vad_filter=True,on_language=detected.append)
    partial_due=time.monotonic()+2
    if self.stop_event.is_set():break
    if self.paused.is_set() or revision!=self._revision:active=[];silence=0;continue
    if text:self.last_text=text;self.event('partial',text=text)
    if final:
     active=[];silence=0
     if text:
      self.awaiting.set();self.event('final',text=text,language=detected[-1] if detected else None)
     else:self.event('state',text='No entendí con suficiente claridad. Repite la frase.',stage='recognition')
  except Exception as exc:
   if not self.stop_event.is_set():
    self.event('error',text='Reconocimiento: '+str(exc)[:350],stage='recognition',
               duration_seconds=round(time.monotonic()-started,2))
    self.stop_event.set()
  finally:
   self.started=False
   if self.stream:
    try:self.stream.close()
    except Exception:pass
   self.stream=None
 def _capture(self,sd,default_device=None):
  while not self.stop_event.is_set():
   self._input_changed.clear()
   selected=self.options.get('input_device')
   started=time.monotonic()
   try:
    device=audio_endpoint(sd,selected,'input') if default_device is None else default_device
    self._capture_route(sd,device,selected)
   except Exception as exc:
    if not self.stop_event.is_set() and not self._input_changed.is_set():
     self.event('error',text='Micrófono: '+str(exc)[:240]+' · Elige otro micrófono en Voz y llamada.',
                stage='capture',duration_seconds=round(time.monotonic()-started,2))
     while not self.stop_event.is_set() and not self._input_changed.wait(.20):pass
 def _capture_route(self,sd,device,selected):
  stream=None
  try:
   import numpy as np
   rate=16000
   try:sd.check_input_settings(device=device,channels=1,dtype='float32',samplerate=rate)
   except Exception:rate=int(sd.query_devices(device,'input')['default_samplerate'])
   count=max(1,int(rate*.1));stream=sd.InputStream(device=device,samplerate=rate,channels=1,dtype='float32',blocksize=count)
   self.stream=stream;running=False;check_default=0.0
   while not self.stop_event.is_set() and not self._input_changed.is_set():
    overlap=bool(self.options.get('streaming_call') and self.on_barge_in and self._playing_audio.is_set())
    muted=self.paused.is_set() or ((self.awaiting.is_set() or self.speaking.is_set()) and not overlap)
    if muted:
     if running:stream.stop();running=False
     self.stop_event.wait(.05);continue
    if not running:
     stream.start();running=True
     self.event('audio_route',direction='input',selected=selected,
                effective=audio_device_name(sd,device,'input'),rate=rate,channels=1)
     self.event('state',text='Micrófono activo · Escuchando')
    if selected in (None,-1,'') and time.monotonic()>=check_default:
     check_default=time.monotonic()+1
     if audio_endpoint(sd,selected,'input')!=device:return
    data,overflow=stream.read(count)
    if overflow:self.event('state',text='Audio saturado · revisa el dispositivo')
    if self.paused.is_set() or self.stop_event.is_set():continue
    chunk=data[:,0].copy()
    self.event('input_level',level=float(np.sqrt(np.mean(chunk*chunk))))
    if rate!=16000:chunk=np.interp(np.linspace(0,len(chunk)-1,1600),np.arange(len(chunk)),chunk).astype('float32')
    if self.awaiting.is_set() or self.speaking.is_set():
     if not overlap or not self._playing_audio.is_set():continue
     accepted=self._echo.interruption(chunk)
     if not accepted:continue
     self.on_barge_in()
     self._revision+=1;self._drain()
     self._barge_prefix=accepted
     self.event('state',text='Interrupción detectada · Escuchando')
     continue
    prefix=getattr(self,'_barge_prefix',[])
    self._barge_prefix=[]
    try:
     for first in prefix:self.audio.put_nowait(first)
     self.audio.put_nowait(chunk)
    except queue.Full:self._revision+=1;self._drain();self.event('state',text='Recuperando audio; habla en frases más cortas')
  finally:
   if stream:
    try:stream.close()
    except Exception:pass
   self.stream=None
 def speak(self,text,expected_epoch=None):
  if self.stop_event.is_set() or self.speaking.is_set():return
  if expected_epoch is not None and (expected_epoch!=self._speech_epoch or self.interrupt_event.is_set()):return
  if expected_epoch is None:self.interrupt_event.clear()
  speech_epoch=self._speech_epoch
  def cancelled():return self.stop_event.is_set() or self.interrupt_event.is_set() or speech_epoch!=self._speech_epoch
  self.speaking.set()
  def work():
   started=time.monotonic();stage='synthesis';playing=False
   try:
    self.event('state',text='Preparando voz')
    import numpy as np,sounddevice as sd
    with tempfile.TemporaryDirectory(prefix='akira_voice_') as tmp:
     folder=Path(tmp);path=folder/'answer.wav';request=folder/'request.json'
     request.write_text(json.dumps({'voice':self.response_voice or self.voice,'path':str(path),'text':clean_speech(text),'rate':self.options.get('rate',180),'volume':self.options.get('volume',.8)}),encoding='utf-8')
     args=[sys.executable,'--speech-worker',str(request)] if getattr(sys,'frozen',False) else [sys.executable,str(Path(__file__).with_name('Akira.py')),'--speech-worker',str(request)]
     if self.options.get('streaming_call'):
      if self._speech_server is None:self._speech_server=SpeechServer()
      self._speech_server.render(json.loads(request.read_text(encoding='utf-8')),cancelled)
     else:
      self.process=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
      deadline=time.monotonic()+35
      while self.process.poll() is None:
       if cancelled() or time.monotonic()>deadline:
        self.process.terminate();self.process.wait(timeout=3)
        if time.monotonic()>deadline:raise RuntimeError('La voz tardó demasiado. Selecciona otra voz e intenta la demostración.')
        return
       self.stop_event.wait(.05)
      if self.process.returncode:raise RuntimeError('El motor de voz no pudo generar audio. Comprueba la instalación de esa voz.')
     if not path.is_file():raise RuntimeError('La voz no generó audio')
     with wave.open(str(path),'rb') as wav:
      if not wav.getnframes():raise RuntimeError('La voz generó un archivo de audio vacío. Prueba otra voz.')
      stage='playback'
      width=wav.getsampwidth();rate=wav.getframerate();channels=wav.getnchannels();selected=self.options.get('output_device')
      if width not in (2,4):raise RuntimeError('Formato de audio no compatible')
      dtype='int16' if width==2 else 'int32';device=audio_endpoint(sd,selected,'output')
      output_rate,output_channels=playback_format(sd,device,rate,channels,dtype)
      with sd.RawOutputStream(samplerate=output_rate,channels=output_channels,dtype=dtype,device=device) as output:
       self.event('audio_route',direction='output',selected=selected,
                  effective=audio_device_name(sd,device,'output'),rate=output_rate,channels=output_channels)
       # Convert at most once per utterance, not every 100 ms in the
       # PortAudio write loop. Repeated NumPy interpolation caused gaps.
       source_audio=wav.readframes(wav.getnframes())
       playback_audio=(source_audio if (rate,channels)==(output_rate,output_channels) else
                       convert_playback(source_audio,dtype,rate,output_rate,channels,output_channels))
       byte_step=max(width*output_channels,int(output_rate*.08)*width*output_channels)
       for offset in range(0,len(playback_audio),byte_step):
        if cancelled():break
        raw=playback_audio[offset:offset+byte_step]
        if not raw:break
        if self.on_barge_in:
         if not playing:
          with self._echo.lock:self._echo.blocks.clear()
          self._echo.candidate=[]
         self._echo.remember(raw,dtype,output_rate,output_channels)
         self._playing_audio.set()
        output.write(raw)
        if not playing:
         playing=True
         self.event('playback_start')
        level=float(np.sqrt(np.mean((np.frombuffer(raw,dtype=dtype).astype('float64')/float(2**(width*8-1)))**2)))
        self.event('playback_level',level=level)
       self._playing_audio.clear()
       if cancelled() and hasattr(output,'abort'):output.abort()
   except Exception as exc:
    if not cancelled():
     detail=str(exc)[:300]
     if stage=='playback':detail+=' · Elige otra salida en Voz y llamada.'
     self.event('error',text=detail,stage=stage,duration_seconds=round(time.monotonic()-started,2))
   finally:
    if playing:self.event('playback_end',duration_seconds=round(time.monotonic()-started,2))
    self._playing_audio.clear();self.process=None;self.speaking.clear()
    if not cancelled():self._drain()
    if not self._response_streaming.is_set() and not self._speech_pending:self.awaiting.clear()
    if not self.stop_event.is_set():self.event('state',text=('Micrófono silenciado' if self.paused.is_set() else 'Reanudando escucha') if self.started else 'Demostración terminada · micrófono desactivado')
  self._threads=[t for t in self._threads if t.is_alive()]
  thread=threading.Thread(target=work,name='AkiraSpeech',daemon=True);self._threads.append(thread);thread.start()
