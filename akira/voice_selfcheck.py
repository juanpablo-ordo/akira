"""Synthetic local speech test; never opens a microphone or audible output."""
import tempfile,threading
from pathlib import Path
from .voice import Voice
from .whisper_local import transcribe


def check():
    installed=Voice().devices()
    if not isinstance(installed.get('voices'),list):raise RuntimeError('Inventario de voces Windows inválido')
    with tempfile.TemporaryDirectory() as folder:
        wav=Path(folder)/'synthetic.wav'
        Voice().run('speak',{'text':'Hello Akira. This is a local speech recognition test.','language':'en-US','audio_path':str(wav)})
        if not wav.is_file():raise RuntimeError('No se generó audio sintético local')
        text=transcribe(wav,'en-US',threading.Event())
        if not all(word in text.lower() for word in ('local','speech','test')):raise RuntimeError('La transcripción sintética no coincide con la frase de prueba')
        return {'status':'LOCAL_SPEECH_OK','transcript':text,'microphone_used':False,'audible_output':False}
