"""Bounded local PCM capture/playback on explicitly selected Qt endpoints."""
from array import array
import math,time,wave


class SpeechWindow:
    """Reject silence and brief clicks before sending audio to a recognizer."""
    def __init__(self,threshold=.006,minimum=.15,silence=.9,maximum=14):
        self.threshold=threshold;self.minimum=minimum;self.silence=silence;self.maximum=maximum
        self.elapsed=0.;self.speech=0.;self.quiet=0.;self.level=0.
    @property
    def voiced(self):return self.speech>=self.minimum
    @property
    def done(self):return self.elapsed>=self.maximum or (self.voiced and self.quiet>=self.silence)
    def feed(self,raw):
        samples=array('h');samples.frombytes(raw[:len(raw)//2*2])
        if not samples:return self.level
        duration=len(samples)/16000;self.elapsed+=duration
        self.level=math.sqrt(sum(float(x)*x for x in samples)/len(samples))/32768
        if self.level>=self.threshold:self.speech+=duration;self.quiet=0.
        else:self.quiet+=duration
        return self.level


def endpoint(kind,selected):
    from PySide6.QtMultimedia import QMediaDevices
    devices=QMediaDevices.audioInputs() if kind=='input' else QMediaDevices.audioOutputs()
    device=next((d for d in devices if bytes(d.id()).decode('utf-8',errors='replace')==selected),None) if selected else (QMediaDevices.defaultAudioInput() if kind=='input' else QMediaDevices.defaultAudioOutput())
    if device is None or device.isNull():raise RuntimeError('Dispositivo de audio no disponible')
    return device


def pcm_format():
    from PySide6.QtMultimedia import QAudioFormat
    fmt=QAudioFormat();fmt.setSampleRate(16000);fmt.setChannelCount(1);fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
    return fmt


def device_format(device):
    fmt=pcm_format()
    return fmt if device.isFormatSupported(fmt) else device.preferredFormat()


def microphone_converter(fmt):
    from .pcm import MicrophonePCM
    return MicrophonePCM(fmt.sampleRate(),fmt.channelCount(),fmt.sampleFormat().name)


def capture(path,selected,cancel,on_level=lambda _:None):
    """Called from the audio worker; owns its Qt objects and event loop."""
    from PySide6.QtCore import QEventLoop,QTimer
    from PySide6.QtMultimedia import QAudioSource,QAudio
    loop=QEventLoop();device=endpoint('input',selected);fmt=device_format(device)
    convert=microphone_converter(fmt)
    source=QAudioSource(device,fmt);source.setBufferSize(max(3200,fmt.bytesForDuration(100000)));stream=source.start()
    if stream is None:source.stop();raise RuntimeError('No se pudo abrir el micrófono seleccionado')
    window=SpeechWindow();chunks=[];errors=[];received=0;started=time.monotonic();timer=QTimer()
    def read():
        nonlocal received
        raw=convert.feed(bytes(stream.readAll()))
        if raw:
            raw=raw[:max(0,448000-received)];received+=len(raw);chunks.append(raw)
            level=window.feed(raw);on_level(level)
    def tick():
        read()
        if source.error()!=QAudio.Error.NoError:
            errors.append('Error al capturar el micrófono seleccionado');loop.quit()
        elif cancel.is_set() or window.done or time.monotonic()-started>=15:loop.quit()
    timer.setInterval(50);timer.timeout.connect(tick);timer.start()
    try:loop.exec()
    finally:timer.stop();source.stop();on_level(0.)
    if errors:raise RuntimeError(errors[0])
    if cancel.is_set() or not window.voiced:return False
    with wave.open(str(path),'wb') as out:
        out.setnchannels(1);out.setsampwidth(2);out.setframerate(16000);out.writeframes(b''.join(chunks))
    return True


def play(path,selected,cancel):
    from PySide6.QtCore import QEventLoop,QTimer,QByteArray,QBuffer,QIODevice
    from PySide6.QtMultimedia import QAudioSink,QAudio
    with wave.open(str(path),'rb') as src:
        if (src.getnchannels(),src.getsampwidth(),src.getframerate())!=(1,2,16000):raise RuntimeError('Formato de voz local inesperado')
        frames=src.getnframes()
        if frames>16000*300:raise RuntimeError('Respuesta de voz demasiado larga')
        raw=src.readframes(frames)
    if cancel.is_set():return
    from .pcm import speaker_pcm
    loop=QEventLoop();device=endpoint('output',selected);fmt=device_format(device)
    raw=speaker_pcm(raw,fmt.sampleRate(),fmt.channelCount(),fmt.sampleFormat().name)
    buffer=QBuffer();buffer.setData(QByteArray(raw));buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    sink=QAudioSink(device,fmt);timer=QTimer();errors=[];started=time.monotonic()
    def tick():
        if sink.error()!=QAudio.Error.NoError:errors.append('Error de salida en el altavoz seleccionado');loop.quit()
        elif cancel.is_set() or sink.state()==QAudio.State.IdleState:loop.quit()
        elif time.monotonic()-started>frames/16000+5:errors.append('La salida de voz no terminó');loop.quit()
    timer.setInterval(50);timer.timeout.connect(tick)
    sink.start(buffer);timer.start()
    try:loop.exec()
    finally:timer.stop();sink.stop();buffer.close()
    if errors:raise RuntimeError(errors[0])
