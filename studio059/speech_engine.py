"""Optional Azure Speech SDK; audio leaves PC only when user enables this mode.
Half-duplex turn-taking with partial transcripts and explicit cancellation.
"""
from .credentials import get as credential
import os,re,time,threading
VOICES={"es-ES":["es-ES-ElviraNeural","es-ES-AlvaroNeural"],"en-US":["en-US-JennyNeural","en-US-GuyNeural"],"zh-CN":["zh-CN-XiaoxiaoNeural","zh-CN-YunxiNeural"]}
class SpeechEngine:
    def __init__(self,credentials=None):
        self.credentials=credentials or credential
        self.lock=threading.RLock();self.cancel=threading.Event();self.active=None;self.busy=False;self.last_language="es-ES";self.input_id="";self.output_id=""
    def _config(self,language,voice=None):
        import azure.cognitiveservices.speech as sdk
        key=self.credentials("AKIRA_AZURE_SPEECH_KEY","");region=self.credentials("AKIRA_AZURE_SPEECH_REGION","")
        if not key or not re.fullmatch(r"[a-z0-9]+",region):raise RuntimeError("Configura clave y región de Azure Speech en el entorno")
        if language=="AUTO":language=self.last_language
        if language not in VOICES:raise ValueError("Idioma no configurado")
        cfg=sdk.SpeechConfig(subscription=key,region=region);cfg.speech_recognition_language=language
        cfg.speech_synthesis_voice_name=voice if voice in VOICES[language] else VOICES[language][0]
        return sdk,cfg
    def _begin(self,obj,kind,cancelled=lambda:False):
        with self.lock:
            if cancelled():return False
            if self.busy:raise RuntimeError("Audio neuronal ocupado")
            self.busy=True;self.cancel.clear();self.active=(obj,kind)
            return True
    def _end(self):
        with self.lock:self.active=None;self.busy=False
    def listen(self,language,on_partial=lambda _:None,cancelled=lambda:False):
        if cancelled():return ""
        sdk,cfg=self._config(language)
        audio=sdk.audio.AudioConfig(device_name=self.input_id) if self.input_id else sdk.audio.AudioConfig(use_default_microphone=True)
        if language=="AUTO":
            cfg.set_property(sdk.PropertyId.SpeechServiceConnection_LanguageIdMode,"AtStart")
            recog=sdk.SpeechRecognizer(speech_config=cfg,audio_config=audio,auto_detect_source_language_config=sdk.languageconfig.AutoDetectSourceLanguageConfig(languages=list(VOICES)))
        else:recog=sdk.SpeechRecognizer(speech_config=cfg,audio_config=audio)
        done=threading.Event();results=[];errors=[]
        def recognized(evt):
            if evt.result.reason==sdk.ResultReason.RecognizedSpeech and evt.result.text.strip():
                if language=="AUTO":
                    detected=sdk.AutoDetectSourceLanguageResult(evt.result).language
                    if detected in VOICES:self.last_language=detected
                else:self.last_language=language
                results.append(evt.result.text.strip());done.set()
        def canceled(evt):
            if not self.cancel.is_set():errors.append("Reconocimiento cancelado: "+str(evt.reason))
            done.set()
        recog.recognizing.connect(lambda evt:on_partial(evt.result.text[:500]) if not self.cancel.is_set() else None)
        recog.recognized.connect(recognized);recog.canceled.connect(canceled);recog.session_stopped.connect(lambda _:done.set())
        with self.lock:
            if not self._begin(recog,"listen",cancelled):return ""
            try:starting=recog.start_continuous_recognition_async()
            except Exception:self._end();raise
        try:
            starting.get()
            deadline=time.monotonic()+25
            while not done.wait(.1) and not self.cancel.is_set() and not cancelled() and time.monotonic()<deadline:pass
            if self.cancel.is_set() or cancelled():return ""
            if errors:raise RuntimeError(errors[0])
            return " ".join(results)
        finally:
            try:recog.stop_continuous_recognition_async().get()
            finally:self._end()
    def speak(self,text,language,voice=None,rate=0,volume=100,on_level=lambda _:None,cancelled=lambda:False):
        if cancelled():return
        import html
        if language=="AUTO":language=self.last_language
        sdk,cfg=self._config(language,voice)
        audio=sdk.audio.AudioOutputConfig(device_name=self.output_id) if self.output_id else sdk.audio.AudioOutputConfig(use_default_speaker=True)
        cfg.set_speech_synthesis_output_format(sdk.SpeechSynthesisOutputFormat.Raw24Khz16BitMonoPcm)
        synth=sdk.SpeechSynthesizer(speech_config=cfg,audio_config=audio)
        from .audio_level import rms
        synth.synthesizing.connect(lambda evt:on_level(rms(evt.result.audio_data)) if not cancelled() else None)
        voice_name=cfg.speech_synthesis_voice_name
        rate=max(-20,min(20,int(rate)))
        ssml='<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="'+language+'"><voice name="'+voice_name+'"><prosody volume="'+str(max(0,min(100,int(volume))))+'" rate="'+str(rate)+'%">'+html.escape(text[:4000])+'</prosody></voice></speak>'
        with self.lock:
            if not self._begin(synth,"speak",cancelled):return
            try:starting=synth.speak_ssml_async(ssml)
            except Exception:self._end();raise
        try:
            result=starting.get()
            if not self.cancel.is_set() and not cancelled() and result.reason!=sdk.ResultReason.SynthesizingAudioCompleted:raise RuntimeError("Síntesis neuronal no completada")
        finally:self._end()
    def stop(self):
        self.cancel.set()
        with self.lock:active=self.active
        if active:
            obj,kind=active
            try:
                if kind=="listen":obj.stop_continuous_recognition_async()
                else:obj.stop_speaking_async()
            except Exception:pass

