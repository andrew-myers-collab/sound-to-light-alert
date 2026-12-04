"""Light patterns (LGT001). Uses only math. Times are in seconds."""

BELL_FLASHES = 3
BELL_ON_S = 0.3
BELL_PERIOD_S = 1.0       # 0.3 s on, 0.7 s off
CRY_ON_S = 0.1
CRY_PERIOD_S = 0.5        # 0.1 s on, 0.4 s off
CRY_HOLD_S = 30.0


def doorbell_pattern(t0):
    """White light: list of (on, off) times."""
    return [(t0 + i * BELL_PERIOD_S, t0 + i * BELL_PERIOD_S + BELL_ON_S)
            for i in range(BELL_FLASHES)]


def cry_pattern(t0, hold_s=CRY_HOLD_S):
    """Amber light: flashes from t0 until t0 + hold_s."""
    out = []
    i = 0
    while i * CRY_PERIOD_S < hold_s:
        on = t0 + i * CRY_PERIOD_S
        out.append((on, on + CRY_ON_S))
        i += 1
    return out


class Lights:
    """Tell which light is on at time t. Call doorbell() and cry() when events occur."""

    def __init__(self):
        self.bell_from = None
        self.cry_from = None
        self.cry_until = -1.0

    def doorbell(self, t):
        self.bell_from = t

    def cry(self, t):
        """Start amber flashes, or extend them to 30 s after t."""
        if t >= self.cry_until:
            self.cry_from = t
        self.cry_until = t + CRY_HOLD_S

    def cry_active(self, t):
        return self.cry_from is not None and t < self.cry_until

    def state(self, t):
        """Return (white_on, amber_on)."""
        white = False
        if self.bell_from is not None:
            d = t - self.bell_from
            white = 0 <= d < BELL_FLASHES * BELL_PERIOD_S and d % BELL_PERIOD_S < BELL_ON_S
        amber = False
        if self.cry_active(t):
            d = t - self.cry_from
            amber = d >= 0 and d % CRY_PERIOD_S < CRY_ON_S
        return white, amber
