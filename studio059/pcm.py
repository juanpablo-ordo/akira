"""Stream native Windows microphone formats into Whisper's 16 kHz mono PCM."""
import numpy as np

_FORMATS = {"Int16": ("<i2", 32768.), "Int32": ("<i4", 2147483648.),
            "UInt8": ("u1", 128.), "Float": ("<f4", 1.)}


class MicrophonePCM:
    def __init__(self, rate, channels, sample_format):
        if not 4000 <= rate <= 384000 or not 1 <= channels <= 32 or sample_format not in _FORMATS:
            raise ValueError("Formato de micrófono no compatible")
        self.rate, self.channels, self.kind = rate, channels, sample_format
        self.dtype, self.unit = _FORMATS[sample_format]
        self.frame_size = np.dtype(self.dtype).itemsize * channels
        self.remainder = b""
        self.tail = np.empty(0)
        self.phase = 0

    def feed(self, chunk):
        raw = self.remainder + chunk
        complete = len(raw) // self.frame_size * self.frame_size
        self.remainder = raw[complete:]
        if not complete:
            return b""
        if (self.rate, self.channels, self.kind) == (16000, 1, "Int16"):
            return raw[:complete]
        frames = np.frombuffer(raw[:complete], self.dtype).reshape(-1, self.channels)
        mono = frames.mean(axis=1)
        if self.kind == "UInt8":
            mono -= 128.
        samples = np.concatenate((self.tail, np.nan_to_num(mono / self.unit)))
        # Integrate over each output sample's time window. Integer phase makes
        # partial USB buffers and 44.1 kHz conversion independent of chunk size.
        ticks = len(samples) * 16000
        edges = np.arange(self.phase, ticks + 1, self.rate, dtype=np.int64)
        if len(edges) < 2:
            self.tail = samples
            return b""
        cumulative = np.r_[0., np.cumsum(samples)]
        integrals = np.interp(edges / 16000., np.arange(len(cumulative)), cumulative)
        values = np.diff(integrals) * 16000. / self.rate
        used, self.phase = divmod(int(edges[-1]), 16000)
        self.tail = samples[used:]
        return np.rint(np.clip(values * 32768., -32768, 32767)).astype("<i2").tobytes()


def speaker_pcm(raw, rate, channels, sample_format):
    if sample_format not in _FORMATS or not 4000 <= rate <= 384000 or not 1 <= channels <= 32:
        raise ValueError("Formato de altavoz no compatible")
    if (rate, channels, sample_format) == (16000, 1, "Int16") or not raw:
        return raw
    source = np.frombuffer(raw, "<i2").astype(float) / 32768.
    positions = np.arange(round(len(source) * rate / 16000.)) * 16000. / rate
    values = np.interp(positions, np.arange(len(source)), source)
    dtype, unit = _FORMATS[sample_format]
    if sample_format != "Float":
        bounds = np.iinfo(dtype)
        values = np.clip(np.rint(values * unit + (128 if sample_format == "UInt8" else 0)), bounds.min, bounds.max)
    return np.repeat(values.astype(dtype), channels).tobytes()

