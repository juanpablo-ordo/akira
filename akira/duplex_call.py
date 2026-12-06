"""Optional simultaneous Azure STT and TTS with headphone-only barge-in.
No claim of acoustic echo cancellation, cloud latency guarantees or streaming LLM.
"""
import threading,queue,html
from .speech_engine import VOICES
class DuplexCall:
    def __init__(self,engine,answer,voice,rate,on_partial):
        self.engine=engine;self.answer=answer;self.voice=voice;self.rate=rate;self.partial=on_partial
        self.cancel=threading.Event();self.lock=threading.RLock();self.running=False
        self.recognizer=None;self.synth=None;self.speaking=False;self.revision=0;self.interrupted=False
        self.turns=queue.Queue(maxsize=6);self.error=None
    def interrupt(self):
        with self.lock:
            self.revision+=1;self.interrupted=True
            if self.speaking and self.synth:
                try:self.synth.stop_speaking_async()
                except Exception:pass
    def stop(self):
        self.cancel.set();self.interrupt()
        with self.lock:r=self.recognizer
        if r:
            try:r.stop_continuous_recognition_async()
            except Exception:pass
    def run(self,language,on_state,on_turn):
        if language not in VOICES:raise ValueError("Llamada simultánea requiere un idioma fijo")
        with self.lock:
            if self.running:raise RuntimeError("Llamada ya activa")
            if self.cancel.is_set():return "Llamada cancelada"
            self.running=True
        r=None;history=[]
        try:
            sdk,cfg=self.engine._config(language,self.voice)
            mic=sdk.audio.AudioConfig(device_name=self.engine.input_id) if self.engine.input_id else sdk.audio.AudioConfig(use_default_microphone=True)
            speaker=sdk.audio.AudioOutputConfig(device_name=self.engine.output_id) if self.engine.output_id else sdk.audio.AudioOutputConfig(use_default_speaker=True)
            r=sdk.SpeechRecognizer(speech_config=cfg,audio_config=mic)
            synth=sdk.SpeechSynthesizer(speech_config=cfg,audio_config=speaker)
            with self.lock:self.recognizer=r;self.synth=synth
            def partial(evt):
                text=evt.result.text.strip()
                if self.cancel.is_set() or not text:return
                self.partial(text[:500])
                with self.lock:
                    if self.speaking and not self.interrupted and len(text)>=3:
                        self.interrupt();on_state("Escuchando")
            def final(evt):
                text=evt.result.text.strip()
                if self.cancel.is_set() or evt.result.reason!=sdk.ResultReason.RecognizedSpeech or not text:return
                with self.lock:
                    self.interrupt()
                    # Drop superseded turns; do not queue multiple commands from stale recognition.
                    while not self.turns.empty():
                        try:self.turns.get_nowait()
                        except queue.Empty:break
                    self.turns.put_nowait((self.revision,text))
            def canceled(evt):
                if not self.cancel.is_set():self.error="Reconocimiento simultáneo cancelado"
                self.cancel.set()
            r.recognizing.connect(partial);r.recognized.connect(final);r.canceled.connect(canceled)
            r.session_stopped.connect(lambda _:self.cancel.set())
            if self.cancel.is_set():return "Llamada cancelada"
            r.start_continuous_recognition_async().get()
            on_state("Escuchando")
            while not self.cancel.is_set():
                try:revision,q=self.turns.get(timeout=.2)
                except queue.Empty:continue
                on_state("Pensando");answer=self.answer(q,history)
                with self.lock:
                    if self.cancel.is_set() or revision!=self.revision:continue
                    history.extend([("user",q),("assistant",answer)]);history=history[-8:]
                    on_turn(q,answer);on_state("Hablando")
                    voice=cfg.speech_synthesis_voice_name
                    rate=max(-20,min(20,int(self.rate)))
                    ssml='<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="'+language+'"><voice name="'+voice+'"><prosody rate="'+str(rate)+'%">'+html.escape(answer[:4000])+'</prosody></voice></speak>'
                    self.interrupted=False;self.speaking=True
                    pending=synth.speak_ssml_async(ssml)
                try:
                    result=pending.get()
                    with self.lock:
                        if not self.cancel.is_set() and not self.interrupted and result.reason!=sdk.ResultReason.SynthesizingAudioCompleted:
                            raise RuntimeError("Síntesis simultánea no completada")
                finally:
                    with self.lock:self.speaking=False
                if not self.cancel.is_set():on_state("Escuchando")
            if self.error:raise RuntimeError(self.error)
            return "Llamada simultánea finalizada"
        finally:
            self.cancel.set()
            with self.lock:
                if self.synth:
                    try:self.synth.stop_speaking_async()
                    except Exception:pass
            try:
                if r:r.stop_continuous_recognition_async().get()
            finally:
                with self.lock:self.running=False;self.recognizer=None;self.synth=None;self.speaking=False
                on_state("En espera")
