"""Doorbell template, learn rule LRN001/LRN002 and match rule DBL001. Uses only math."""
import math

from soundlight import config as C


def cosine(a, b):
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b):
        dot += x * y
        na += x * x
        nb += y * y
    if na == 0 or nb == 0:
        return 0.0
    return dot / math.sqrt(na * nb)


class Template:
    def __init__(self, name, bands, dur_min_s, dur_max_s, n):
        self.name = name
        self.bands = bands
        self.dur_min_s = dur_min_s
        self.dur_max_s = dur_max_s
        self.n = n

    def to_dict(self):
        return {"name": self.name, "bands": list(self.bands),
                "dur_min_s": self.dur_min_s, "dur_max_s": self.dur_max_s, "n": self.n}

    @classmethod
    def from_dict(cls, d):
        bands = [float(v) for v in d["bands"]]
        if len(bands) != C.BANDS:
            raise ValueError("template needs %d band values" % C.BANDS)
        return cls(str(d["name"]), bands, float(d["dur_min_s"]), float(d["dur_max_s"]), int(d["n"]))


def learn(recordings, name):
    """Build a template. Each recording is (band_vector, duration_s) of its largest event,
    or None when the recording has no event. Return (template, None) or (None, reason)."""
    for i, rec in enumerate(recordings):
        if rec is None:
            return None, "LRN002: recording %d has no event" % (i + 1)
    for i in range(len(recordings)):
        for j in range(i + 1, len(recordings)):
            sim = cosine(recordings[i][0], recordings[j][0])
            if sim < C.LEARN_SIM_MIN:
                return None, ("LRN002: recordings %d and %d disagree (similarity %.2f, need %.2f)"
                              % (i + 1, j + 1, sim, C.LEARN_SIM_MIN))
    total = [0.0] * C.BANDS
    for vec, _ in recordings:
        for k in range(C.BANDS):
            total[k] += vec[k]
    norm = math.sqrt(sum(v * v for v in total))
    bands = [v / norm for v in total]
    durs = [d for _, d in recordings]
    return Template(name, bands, 0.8 * min(durs), 1.2 * max(durs), len(recordings)), None


def similarity(template, vec, dur_s):
    """DBL001 score. Return None when the duration is outside the template window."""
    if dur_s < template.dur_min_s or dur_s > template.dur_max_s:
        return None
    return cosine(template.bands, vec)


class DoorbellDetector:
    """Match closed events to templates. Allow one doorbell per template every 5 s."""

    def __init__(self, templates):
        self.templates = list(templates)
        self.last = {}

    def match(self, start_s, dur_s, vec):
        """Return (name, similarity) for the best matching template, or None."""
        best = None
        for t in self.templates:
            sim = similarity(t, vec, dur_s)
            if sim is None or sim < C.SIM_MIN:
                continue
            if t.name in self.last and start_s - self.last[t.name] < C.HOLD_BELL_S:
                continue
            if best is None or sim > best[1]:
                best = (t.name, sim)
        if best is not None:
            self.last[best[0]] = start_s
        return best
