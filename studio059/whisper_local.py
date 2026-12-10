"""Pinned whisper.cpp subprocess adapter; recordings never leave this PC."""
from pathlib import Path
import os,subprocess,sys,time

MODEL='ggml-small-q5_1.bin'
MODEL_SHA='ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb'
LANGUAGES={'es-ES':'es','en-US':'en','zh-CN':'zh','AUTO':'auto'}


def components():
    root=Path(sys.executable).parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]/'dist'/'AKIRA'
    return root/'components'/'whisper'/'Release'/'whisper-cli.exe',root/'components'/MODEL


def available():
    if all(p.is_file() for p in components()):
        return True
    from importlib.util import find_spec
    return find_spec('faster_whisper') is not None


def transcribe(wav,language,cancel,paths=None):
    if language not in LANGUAGES:raise ValueError('Idioma de reconocimiento no configurado')
    exe,model=paths or components()
    if cancel.is_set():return ''
    if paths is None and not (exe.is_file() and model.is_file()):
        from faster_whisper.audio import decode_audio
        from voice_session import recognition_model, transcribe_with_recovery
        from windows_identity import application_root
        audio=decode_audio(str(wav),sampling_rate=16000)
        recognizer=recognition_model(application_root(),'small')
        if cancel.is_set():return ''
        text=transcribe_with_recovery(recognizer,audio,None if language=='AUTO' else LANGUAGES[language])
        return '' if cancel.is_set() else text
    if not exe.is_file() or not model.is_file():raise RuntimeError('Falta el reconocedor indicado.')
    target=Path(wav).with_name('recognized')
    args=[str(exe),'-m',str(model),'-f',str(wav),'-l',LANGUAGES[language],'-t',str(min(4,os.cpu_count() or 2)),'-otxt','-of',str(target),'-nt','-np']
    # Redirect diagnostics to a temporary file so a full stderr pipe cannot deadlock.
    log=target.with_suffix('.log');textfile=target.with_suffix('.txt')
    try:
        with log.open('wb') as output:
            process=subprocess.Popen(args,stdout=output,stderr=output,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            deadline=time.monotonic()+60
            try:
                while process.poll() is None:
                    if cancel.wait(.05):return ''
                    if time.monotonic()>deadline:raise RuntimeError('Tiempo de reconocimiento local agotado')
                if cancel.is_set():return ''
                if process.returncode:raise RuntimeError('El reconocedor local no pudo procesar el audio; repara sus componentes')
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:process.wait(timeout=3)
                    except subprocess.TimeoutExpired:process.kill();process.wait(timeout=3)
        if not textfile.is_file() or textfile.stat().st_size>16000:raise RuntimeError('Transcripción local ausente o demasiado larga')
        return ' '.join(textfile.read_text(encoding='utf-8-sig').split())[:4000]
    finally:log.unlink(missing_ok=True);textfile.unlink(missing_ok=True)
