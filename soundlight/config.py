"""Shared constants. The firmware imports this file too."""
import math

SR = 16000            # sample rate in Hz
N = 512               # frame length in samples (32 ms)
HOP = 256             # hop in samples (16 ms)
FRAME_S = N / SR
HOP_S = HOP / SR
LN10 = math.log(10.0)

BANDS = 48            # log-spaced bands for the doorbell spectrum
BAND_LO = 200.0
BAND_HI = 6000.0

EVENT_DB = 15         # level above the noise floor that counts as sound
SIM_MIN = 0.85        # minimum doorbell similarity
LEARN_SIM_MIN = 0.80  # recordings must agree at least this much
VOICED_NACF = 0.6
F0_LO = 250
F0_HI = 700
SEG_MIN_S = 0.3
SEG_MAX_S = 2.0
BOUT_N = 3
BOUT_WIN_S = 6.0
VOICED_FRAC = 0.4

EVENT_MIN_S = 0.1
EVENT_GAP_S = 0.15
HOLD_BELL_S = 5.0
HOLD_CRY_S = 30.0
FLOOR_RATE = 0.01

PITCH_SR = 8000       # rate after decimation by 2
LOWPASS_HZ = 3500
LAG_MIN = 11
LAG_MAX = 32


def _ceil_frames(seconds):
    return int(math.ceil(seconds / HOP_S - 1e-9))


def _floor_frames(seconds):
    return int(math.floor(seconds / HOP_S + 1e-9))


# Durations in frames. A run of n frames lasts n * HOP_S seconds.
EVENT_MIN_FRAMES = _ceil_frames(EVENT_MIN_S)
EVENT_GAP_FRAMES = _floor_frames(EVENT_GAP_S)
SEG_MIN_FRAMES = _ceil_frames(SEG_MIN_S)
SEG_MAX_FRAMES = _floor_frames(SEG_MAX_S)
BOUT_WIN_FRAMES = _floor_frames(BOUT_WIN_S)
