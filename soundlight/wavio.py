"""Read and write 16 kHz mono 16-bit WAV files."""
import struct
import wave

from soundlight import config as C


class WavError(Exception):
    pass


def read(path):
    """Return a list of floats in -1..1."""
    try:
        with wave.open(path, "rb") as w:
            ch, width, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
            if ch != 1 or width != 2 or rate != C.SR:
                raise WavError("%s: need mono 16-bit %d Hz, got %d channel(s), %d-bit, %d Hz"
                               % (path, C.SR, ch, width * 8, rate))
            raw = w.readframes(n)
    except (OSError, EOFError, wave.Error) as e:
        raise WavError("%s: %s" % (path, e))
    return [v / 32768.0 for v in struct.unpack("<%dh" % (len(raw) // 2), raw)]


def write(path, samples, rate=C.SR):
    ints = [max(-32768, min(32767, int(round(v * 32767.0)))) for v in samples]
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack("<%dh" % len(ints), *ints))
