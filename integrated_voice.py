"""The Studio 0.5.9 neural voice uses the classic conversation and controls."""
import threading
from voice_session import VoiceSession, clean_speech
from studio059.speech_engine import SpeechEngine, VOICES


class NeuralSession(VoiceSession):
    def __init__(self,root,emit,options,voice):
        super().__init__(root,emit,options,voice)
        from akira_secrets import get_secret
        credentials=lambda key,default='':get_secret(key.removeprefix('AKIRA_')) or default
        self.listener=SpeechEngine(credentials);self.speaker=SpeechEngine(credentials)
        self.listener.input_id=options.get('azure_input','')
        self.speaker.output_id=options.get('azure_output','')
        lang=options.get('language','es')
        self.input_language={'es':'es-ES','en':'en-US','zh':'zh-CN','auto':'AUTO'}.get(lang,lang)
        if self.input_language not in (*VOICES,'AUTO'):raise ValueError('Selecciona español, inglés, mandarín o detección automática para la voz neuronal.')
        self.language='es-ES' if self.input_language=='AUTO' else self.input_language

    def _run(self):
        try:
            self.event('state',text='Voz neuronal conectada. El audio se procesa en Azure Speech.')
            while not self.stop_event.is_set():
                if self.paused.is_set() or self.awaiting.is_set() or self.speaking.is_set():
                    self.stop_event.wait(.1);continue
                self.event('state',text='Escuchando')
                text=self.listener.listen(self.input_language,lambda s:self.event('partial',text=s))
                self.language=self.listener.last_language
                if text and not self.stop_event.is_set() and not self.paused.is_set():
                    self.awaiting.set();self.last_text=text
                    self.event('final',text=text,language=self.language.split('-')[0])
        except Exception as exc:
            if not self.stop_event.is_set():self.event('error',text=str(exc),stage='recognition')

    def speak(self,text,expected_epoch=None):
        if self.stop_event.is_set() or self.speaking.is_set():return
        if expected_epoch is not None and (expected_epoch!=self._speech_epoch or self.interrupt_event.is_set()):return
        if expected_epoch is None:self.interrupt_event.clear()
        self.speaking.set()
        def work():
            try:
                self.event('playback_start')
                self.speaker.speak(clean_speech(text),self.language,
                    VOICES[self.language][0],round((self.options.get('rate',160)-160)/4),
                    volume=100*float(self.options.get('volume',1)),
                    on_level=lambda value:self.event('playback_level',level=value))
            except Exception as exc:
                if not self.stop_event.is_set():self.event('error',text=str(exc),stage='synthesis')
            finally:
                self.speaking.clear();self.event('playback_end')
                if not self._response_streaming.is_set() and not self._speech_pending:self.awaiting.clear()
        thread=threading.Thread(target=work,name='AkiraNeuralVoice',daemon=True)
        self._threads.append(thread);thread.start()

    def interrupt(self):
        self.speaker.stop()
        super().interrupt()

    def pause(self):
        self.listener.stop()
        super().pause()

    def stop(self):
        self.listener.stop();self.speaker.stop()
        super().stop()
