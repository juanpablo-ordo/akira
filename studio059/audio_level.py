"""PCM16 signal level, not an estimate of acoustic echo or playback timing."""
from array import array
from math import sqrt
def rms(data):
    values=array("h");values.frombytes(data[:len(data)//2*2])
    return min(1.,sqrt(sum(float(v)*v for v in values)/len(values))/32768) if values else 0.

