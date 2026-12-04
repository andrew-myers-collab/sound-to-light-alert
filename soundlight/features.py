"""Frame level, noise floor, event finder and band vector. Uses only math."""
import math

from soundlight import config as C
from soundlight import fft

_window = []
_bin_band = []


def hann(n=C.N):
    return [0.5 - 0.5 * math.cos(2 * math.pi * i / n) for i in range(n)]


def level_db(frame):
    """Frame level. A full-scale sine reads 0 dB."""
    total = 0.0
    for x in frame:
        total += x * x
    return 10 * math.log(total / len(frame) + 1e-12) / C.LN10 + 3.01


class NoiseFloor:
    """Slow noise floor. It falls at once and rises 1 % of the gap per frame."""

    def __init__(self):
        self.floor = None

    def update(self, level):
        """Return True when the frame is loud. Update the floor on quiet frames."""
        if self.floor is None:
            self.floor = level
            return False
        if level >= self.floor + C.EVENT_DB:
            return True
        if level < self.floor:
            self.floor = level
        else:
            self.floor += C.FLOOR_RATE * (level - self.floor)
        return False


class EventFinder:
    """Find runs of loud frames. Merge gaps of up to EVENT_GAP_FRAMES."""

    def __init__(self):
        self.start = None
        self.last = None

    def update(self, idx, loud):
        """Return (first, last) frame numbers when an event ends, else None."""
        if loud:
            if self.start is None:
                self.start = idx
            self.last = idx
            return None
        if self.start is not None and idx - self.last > C.EVENT_GAP_FRAMES:
            return self.flush()
        return None

    def flush(self):
        """Close the open run. Return it only if it is long enough."""
        found = None
        if self.start is not None:
            if self.last - self.start + 1 >= C.EVENT_MIN_FRAMES:
                found = (self.start, self.last)
            self.start = None
            self.last = None
        return found


def band_edges():
    ratio = C.BAND_HI / C.BAND_LO
    return [C.BAND_LO * ratio ** (i / C.BANDS) for i in range(C.BANDS + 1)]


def bin_bands():
    """For each FFT bin, the band number whose range holds the bin center, or -1."""
    if not _bin_band:
        edges = band_edges()
        for k in range(C.N // 2 + 1):
            f = k * C.SR / C.N
            band = -1
            for b in range(C.BANDS):
                if edges[b] <= f < edges[b + 1]:
                    band = b
                    break
            _bin_band.append(band)
    return _bin_band


def band_vector(power):
    """48-band log spectrum, mean removed, scaled to unit length."""
    sums = [0.0] * C.BANDS
    for k, b in enumerate(bin_bands()):
        if b >= 0:
            sums[b] += power[k]
    logs = [math.log(1e-9 + s) / C.LN10 for s in sums]
    mean = sum(logs) / C.BANDS
    logs = [v - mean for v in logs]
    norm = math.sqrt(sum(v * v for v in logs))
    if norm == 0:
        return logs
    return [v / norm for v in logs]


def power_spectrum(frame):
    """Power of bins 0..N/2 of the Hann-windowed frame, divided by the window energy."""
    if not _window:
        _window.extend(hann())
    w = _window
    re = [frame[i] * w[i] for i in range(C.N)]
    im = [0.0] * C.N
    fft.fft(re, im)
    wss = sum(v * v for v in w)
    return [(re[k] * re[k] + im[k] * im[k]) / wss for k in range(C.N // 2 + 1)]
