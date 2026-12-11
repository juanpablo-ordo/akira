"""Hands-free turn loop using the existing audio adapters. No implicit microphone capture."""
import threading,time
class Call:
    def __init__(self,listen,answer,speak,stop_audio):
        self.listen=listen;self.answer=answer;self.speak=speak;self.stop_audio=stop_audio
        self.cancel=threading.Event();self.lock=threading.RLock();self.running=False
    def stop(self):
        self.cancel.set();self.stop_audio()
    def run(self,language,on_state,on_turn):
        with self.lock:
            if self.running:raise RuntimeError("Llamada activa")
            if self.cancel.is_set():return 'Llamada cancelada'
            self.running=True
        history=[]
        try:
            while not self.cancel.is_set():
                on_state("Escuchando")
                question=self.listen(language)
                if self.cancel.is_set():break
                if not question:
                    self.cancel.wait(.3);continue
                on_state("Pensando")
                answer=self.answer(question,history)
                if self.cancel.is_set():break
                history.extend([("user",question),("assistant",answer)])
                on_turn(question,answer);on_state("Hablando")
                if not self.cancel.is_set():self.speak(answer,language)
            return "Llamada finalizada"
        finally:
            self.cancel.set()
            with self.lock:self.running=False
            on_state("En espera")

