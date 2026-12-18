"""The Studio 0.5.9 neural voice uses the classic conversation and controls."""
import threading
from voice_session import VoiceSession, clean_speech
from studio059.speech_engine import SpeechEngine, VOICES

def recognition_language(language):
    code={'es':'es-ES','en':'en-US','zh':'zh-CN','auto':'AUTO',None:'AUTO'}.get(language,language)
    if code not in (*VOICES,'AUTO'):
        raise ValueError('Selecciona español, inglés, mandarín o detección automática para la voz neuronal.')
    return code

def inventory():
    from PySide6.QtMultimedia import QMediaDevices
    devices={}
    for kind,items in (('inputs',QMediaDevices.audioInputs()),('outputs',QMediaDevices.audioOutputs())):
        devices[kind]=[{'id':bytes(d.id()).decode('utf-8',errors='replace'),'name':d.description()}
                       for d in items]
    voices=[{'id':name,'name':name,'language':language,'engine':'azure','installed':True}
            for language,names in VOICES.items() for name in names]
    return {'voices':voices,'devices':devices,'catalog_error':''}


class NeuralSession(VoiceSession):
    def __init__(self,root,emit,options,voice):
        super().__init__(root,emit,options,voice)
        from akira_secrets import get_secret
        credentials=lambda key,default='':get_secret(key.removeprefix('AKIRA_')) or default
        self.listener=SpeechEngine(credentials);self.speaker=SpeechEngine(credentials)
        self.listener.input_id=options.get('azure_input','')
        self.speaker.output_id=options.get('azure_output','')
        self.input_language=recognition_language(options.get('language','es'))
        self.language='es-ES' if self.input_language=='AUTO' else self.input_language

    def configure_audio(self,*,input_device,output_device,language,rate,volume,voice=None):
        code=recognition_language(language)
        changed=code!=self.input_language or input_device!=self.listener.input_id
        output_changed=output_device!=self.speaker.output_id
        super().configure_audio(input_device=input_device,output_device=output_device,
                                language=language,rate=rate,volume=volume,voice=voice)
        self.listener.input_id='' if input_device in (None,-1,'') else input_device
        self.speaker.output_id='' if output_device in (None,-1,'') else output_device
        self.input_language=code
        if code!='AUTO':self.language=code
        if changed:self.listener.stop()
        if output_changed:self.speaker.stop()

    def _run(self):
        try:
            self.event('state',text='Voz neuronal conectada. El audio se procesa en Azure Speech.')
            while not self.stop_event.is_set():
                if self.paused.is_set() or self.awaiting.is_set() or self.speaking.is_set():
                    self.stop_event.wait(.1);continue
                self.event('state',text='Escuchando')
                revision=self._revision
                text=self.listener.listen(self.input_language,lambda s:self.event('partial',text=s),
                    cancelled=lambda:self.stop_event.is_set() or self.paused.is_set() or revision!=self._revision)
                self.language=self.listener.last_language
                if text and revision==self._revision and not self.stop_event.is_set() and not self.paused.is_set():
                    self.awaiting.set();self.last_text=text
                    self.event('final',text=text,language=self.language.split('-')[0])
        except Exception as exc:
            if not self.stop_event.is_set():
                self.event('error',text=str(exc),stage='recognition');self.stop_event.set()
        finally:self.started=False

    def speak(self,text,expected_epoch=None):
        if self.stop_event.is_set() or self.speaking.is_set():return
        if expected_epoch is not None and (expected_epoch!=self._speech_epoch or self.interrupt_event.is_set()):return
        if expected_epoch is None:self.interrupt_event.clear()
        epoch=self._speech_epoch
        self.speaking.set()
        def work():
            try:
                if self.stop_event.is_set() or epoch!=self._speech_epoch or self.interrupt_event.is_set():return
                self.event('playback_start')
                selected=self.voice.get('id')
                selected=selected if selected in VOICES[self.language] else VOICES[self.language][0]
                self.speaker.speak(clean_speech(text),self.language,
                    selected,round((self.options.get('rate',160)-160)/4),
                    volume=100*float(self.options.get('volume',1)),
                    on_level=lambda value:self.event('playback_level',level=value),
                    cancelled=lambda:self.stop_event.is_set() or epoch!=self._speech_epoch or self.interrupt_event.is_set())
            except Exception as exc:
                if not self.stop_event.is_set():self.event('error',text=str(exc),stage='synthesis')
            finally:
                self.speaking.clear();self.event('playback_end')
                if not self._response_streaming.is_set() and not self._speech_pending:self.awaiting.clear()
        thread=threading.Thread(target=work,name='AkiraNeuralVoice',daemon=True)
        self._threads.append(thread);thread.start()

    def interrupt(self):
        super().interrupt()
        self.speaker.stop()

    def pause(self):
        super().pause()
        self.listener.stop()

    def stop(self):
        self.stop_event.set()
        self.listener.stop();self.speaker.stop()
        super().stop()
