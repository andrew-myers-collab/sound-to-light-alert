"""CircuitPython 9 firmware for soundlight. NOT bench-tested.

Copy this file to the board as code.py. Copy the soundlight folder to the board too, but
only these files: __init__.py, config.py, fft.py, features.py, doorbell.py, cry.py,
lights.py, engine.py. They are the same core files the PC tests run.

The firmware never writes audio. It writes only bell.json (48 numbers and two durations).
"""
import array
import json
import time

import analogbufio
import board
import digitalio

from soundlight import config as C
from soundlight import doorbell, engine, features, lights

try:
    from ulab import numpy as np
except ImportError:
    np = None

# Change these names to match your board and wiring.
MIC_PIN = board.A0
BUTTON_PIN = board.D5       # button to ground
WHITE_PIN = board.D6        # drives the transistor for the white LED
AMBER_PIN = board.D9        # drives the transistor for the amber LED
TEMPLATE_FILE = "bell.json"
LEARN_HOLD_S = 3.0
LEARN_WINDOW_S = 60.0
LEARN_RINGS = 3


def make_spectrum():
    """Use the ulab FFT when it exists. Else use the core FFT."""
    if np is None:
        return features.power_spectrum
    win = features.hann()
    wss = sum(w * w for w in win)
    win = np.array(win)

    def spectrum(frame):
        re, im = np.fft.fft(np.array(frame) * win)
        return ((re * re + im * im)[:C.N // 2 + 1] / wss).tolist()
    return spectrum


def load_templates():
    try:
        with open(TEMPLATE_FILE) as f:
            return [doorbell.Template.from_dict(json.load(f))]
    except (OSError, ValueError, KeyError):
        return []


def save_template(tpl):
    with open(TEMPLATE_FILE, "w") as f:    # the board drive must be writable; see the README
        json.dump(tpl.to_dict(), f)


def output(pin):
    io = digitalio.DigitalInOut(pin)
    io.direction = digitalio.Direction.OUTPUT
    return io


def read_hop(adc, buf):
    """Read one hop. Remove the DC offset. Return floats in -1..1."""
    adc.readinto(buf)
    mean = sum(buf) / len(buf)
    return [(v - mean) / 32768.0 for v in buf]


def blink(led, times, on_s=0.15, off_s=0.15):
    for _ in range(times):
        led.value = True
        time.sleep(on_s)
        led.value = False
        time.sleep(off_s)


def learn_mode(adc, buf, spectrum, white, amber):
    """Collect LEARN_RINGS doorbell sounds within LEARN_WINDOW_S. Return a template or None."""
    lis = engine.Listener((), spectrum)
    sounds = []
    white.value = True
    end = time.monotonic() + LEARN_WINDOW_S
    while time.monotonic() < end and len(sounds) < LEARN_RINGS:
        for ev in lis.feed(read_hop(adc, buf)):
            if ev["kind"] == "sound":
                sounds.append((ev["vec"], ev["dur_s"]))
                blink(amber, 1)
                white.value = True
    white.value = False
    if len(sounds) < LEARN_RINGS:
        print("LEARN: timeout")
        blink(amber, 5)
        return None
    tpl, why = doorbell.learn(sounds[:LEARN_RINGS], "front")
    if tpl is None:
        print(why)
        blink(amber, 5)
        return None
    save_template(tpl)
    blink(white, 3)
    return tpl


def main():
    adc = analogbufio.BufferedIn(MIC_PIN, sample_rate=C.SR)
    buf = array.array("H", [0] * C.HOP)
    button = digitalio.DigitalInOut(BUTTON_PIN)
    button.direction = digitalio.Direction.INPUT
    button.pull = digitalio.Pull.UP
    white, amber = output(WHITE_PIN), output(AMBER_PIN)
    spectrum = make_spectrum()
    lis = engine.Listener(load_templates(), spectrum)
    show = lights.Lights()
    held_since = None
    while True:
        hop = read_hop(adc, buf)
        t0 = time.monotonic()
        for ev in lis.feed(hop):
            if ev["kind"] == "doorbell":
                show.doorbell(t0)
            elif ev["kind"] == "cry" or (ev["kind"] == "segment" and show.cry_active(t0)):
                show.cry(t0)
        if not button.value:
            held_since = held_since or t0
            if t0 - held_since >= LEARN_HOLD_S:
                tpl = learn_mode(adc, buf, spectrum, white, amber)
                lis = engine.Listener([tpl] if tpl else load_templates(), spectrum)
                held_since = None
        else:
            held_since = None
        white.value, amber.value = show.state(t0)
        if time.monotonic() - t0 > C.HOP_S:
            print("OVERRUN")


main()
