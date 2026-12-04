"""Stream engine used by the CLI and the firmware. Uses only math and sibling core modules."""
from soundlight import config as C
from soundlight import cry, doorbell, features


class Listener:
    """Feed it one hop (256 samples, floats in -1..1) at a time.

    Each call returns a list of event dicts with keys kind, name, t_s, score.
    Kinds: doorbell, cry, segment (cry segment) and sound (closed event; has dur_s and vec).
    The spectrum function is replaceable so the firmware can use a faster FFT.
    """

    def __init__(self, templates=(), spectrum=None):
        self.spectrum = spectrum or features.power_spectrum
        self.bell = doorbell.DoorbellDetector(templates)
        self.cry = cry.CryDetector()
        self.floor = features.NoiseFloor()
        self.finder = features.EventFinder()
        self.prev = None
        self.idx = -1
        self.acc = [0.0] * (C.N // 2 + 1)
        self.count = 0

    def set_templates(self, templates):
        self.bell = doorbell.DoorbellDetector(templates)

    def feed(self, hop):
        """Process one hop of C.HOP samples."""
        prev, self.prev = self.prev, list(hop)
        if prev is None:
            return []
        self.idx += 1
        return self._frame(prev + self.prev)

    def finish(self):
        """Close open runs at the end of a recording."""
        out = []
        open_run = self.finder.start is not None
        out += self._ended(open_run, self.finder.flush())
        for kind, t, score in self.cry.flush():
            out.append(self._cry_event(kind, t, score))
        return out

    def _frame(self, frame):
        out = []
        idx = self.idx
        loud = self.floor.update(features.level_db(frame))
        voiced = False
        if loud:
            p = self.spectrum(frame)
            for k in range(len(p)):
                self.acc[k] += p[k]
            self.count += 1
            best, f0 = cry.pitch(cry.decimate(frame))
            voiced = cry.is_voiced(best, f0, True)
        open_run = self.finder.start is not None
        out += self._ended(open_run, self.finder.update(idx, loud))
        for kind, t, score in self.cry.update(idx, voiced):
            out.append(self._cry_event(kind, t, score))
        return out

    def _ended(self, open_run, ev):
        """Run after the event finder. Reset the spectrum sum when a run ended."""
        if ev:
            return self._closed(ev)
        if open_run and self.finder.start is None:
            self.acc = [0.0] * len(self.acc)
            self.count = 0
        return []

    def _closed(self, ev):
        """Handle a finished event: report it and test it as a doorbell."""
        start_s = cry.frame_time(ev[0])
        dur_s = (ev[1] - ev[0] + 1) * C.HOP_S
        mean = [v / self.count for v in self.acc]
        vec = features.band_vector(mean)
        self.acc = [0.0] * len(self.acc)
        self.count = 0
        out = [{"kind": "sound", "name": "", "t_s": start_s, "score": 0.0,
                "dur_s": dur_s, "vec": vec}]
        hit = self.bell.match(start_s, dur_s, vec)
        if hit:
            out.append({"kind": "doorbell", "name": hit[0], "t_s": start_s, "score": hit[1]})
        return out

    def _cry_event(self, kind, t, score):
        return {"kind": kind, "name": "cry" if kind == "cry" else "", "t_s": t, "score": score}
