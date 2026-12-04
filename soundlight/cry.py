"""Pitch (decimated autocorrelation) and cry rules CRY001 to CRY003. Uses only math."""
import math

from soundlight import config as C


def lowpass(x, fc=C.LOWPASS_HZ, fs=C.SR, q=0.7071):
    """RBJ low-pass biquad. State starts at zero."""
    w0 = 2 * math.pi * fc / fs
    alpha = math.sin(w0) / (2 * q)
    cw = math.cos(w0)
    a0 = 1 + alpha
    b0 = (1 - cw) / 2 / a0
    b1 = (1 - cw) / a0
    a1 = -2 * cw / a0
    a2 = (1 - alpha) / a0
    x1 = x2 = y1 = y2 = 0.0
    out = []
    for v in x:
        y = b0 * v + b1 * x1 + b0 * x2 - a1 * y1 - a2 * y2
        x2 = x1
        x1 = v
        y2 = y1
        y1 = y
        out.append(y)
    return out


def decimate(frame):
    """Low-pass the frame, then keep every second sample."""
    return lowpass(frame)[::2]


def nacf(x, lag):
    """Normalized autocorrelation of x at one lag."""
    m = len(x) - lag
    num = 0.0
    e0 = 0.0
    e1 = 0.0
    for n in range(m):
        a = x[n]
        b = x[n + lag]
        num += a * b
        e0 += a * a
        e1 += b * b
    if e0 == 0 or e1 == 0:
        return 0.0
    return num / math.sqrt(e0 * e1)


def pitch(x):
    """Return (best NACF, f0 in Hz) for lags LAG_MIN..LAG_MAX at 8000 Hz."""
    vals = [nacf(x, lag) for lag in range(C.LAG_MIN, C.LAG_MAX + 1)]
    i = max(range(len(vals)), key=lambda k: vals[k])
    lag = float(C.LAG_MIN + i)
    if 0 < i < len(vals) - 1:
        y0, y1, y2 = vals[i - 1], vals[i], vals[i + 1]
        den = y0 - 2 * y1 + y2
        if den != 0:
            lag += 0.5 * (y0 - y2) / den
    return vals[i], C.PITCH_SR / lag


def is_voiced(best_nacf, f0, loud):
    """CRY001 voiced frame."""
    return loud and best_nacf >= C.VOICED_NACF and C.F0_LO <= f0 <= C.F0_HI


def frame_time(idx):
    return idx * C.HOP_S


class CryDetector:
    """CRY002 segments and CRY003 alerts from a stream of voiced flags."""

    def __init__(self):
        self.run_start = None
        self.run_last = None
        self.starts = []      # start frame of each past segment
        self.voiced = []      # frame number of each recent voiced frame
        self.alert_end = None

    def update(self, idx, voiced):
        """Return a list of (kind, end_time_s, score) tuples. Kinds: segment, cry."""
        out = []
        if voiced:
            if self.run_start is not None and idx - self.run_last > 2:
                out += self._close()
            if self.run_start is None:
                self.run_start = idx
            self.run_last = idx
            self.voiced.append(idx)
            while self.voiced[0] <= idx - C.BOUT_WIN_FRAMES - 3:
                self.voiced.pop(0)
        elif self.run_start is not None and idx - self.run_last >= 2:
            out += self._close()
        return out

    def flush(self):
        return self._close() if self.run_start is not None else []

    def _close(self):
        start, last = self.run_start, self.run_last
        self.run_start = None
        self.run_last = None
        n = last - start + 1
        if n < C.SEG_MIN_FRAMES or n > C.SEG_MAX_FRAMES:
            return []
        end_s = frame_time(last) + C.FRAME_S
        out = [("segment", end_s, 1.0)]
        floor_idx = last - C.BOUT_WIN_FRAMES
        self.starts.append(start)
        self.starts = [s for s in self.starts if s > floor_idx]
        self.voiced = [v for v in self.voiced if v > floor_idx]
        frac = len(self.voiced) / C.BOUT_WIN_FRAMES
        if len(self.starts) >= C.BOUT_N and frac >= C.VOICED_FRAC:
            if self.alert_end is None or end_s - self.alert_end >= C.HOLD_CRY_S:
                self.alert_end = end_s
                out.append(("cry", end_s, frac))
        return out
